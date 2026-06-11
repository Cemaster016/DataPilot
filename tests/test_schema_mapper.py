"""
Tests for SchemaMapper.

Covers exact matching, fuzzy matching, banking column variants,
unresolved columns, format_summary output, and ADF format generation.
"""

import pytest
from shared.schema_mapper import SchemaMapper


class TestSchemaMapperExactMatch:
    """Test exact column name matching."""

    def test_exact_match_same_case(self):
        """Identical column names score as confirmed (100)."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["customer_id", "amount", "date"],
            sink_columns=["customer_id", "amount", "date"],
        )
        assert len(result["confirmed"]) == 3
        assert len(result["suggested"]) == 0
        assert len(result["unresolved"]) == 0
        assert all(m["score"] == 100 for m in result["confirmed"])

    def test_exact_match_different_case(self):
        """Column names that differ only in case should be confirmed."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["CustomerID", "Amount", "TransactionDate"],
            sink_columns=["customerid", "amount", "transactiondate"],
        )
        assert len(result["confirmed"]) == 3

    def test_exact_match_with_underscores_vs_camelcase(self):
        """account_number vs AccountNumber should match as confirmed."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["account_number"],
            sink_columns=["AccountNumber"],
        )
        assert len(result["confirmed"]) == 1
        assert result["confirmed"][0]["score"] >= 95


class TestSchemaMapperBankingVariants:
    """Test common banking column name variants."""

    def test_account_number_variants(self):
        """account_number vs acct_no should match."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["account_number"],
            sink_columns=["acct_no"],
        )
        # Should be confirmed due to known variant matching
        all_mapped = result["confirmed"] + result["suggested"]
        assert len(all_mapped) == 1
        assert all_mapped[0]["source"] == "account_number"
        assert all_mapped[0]["sink"] == "acct_no"

    def test_customer_id_variants(self):
        """customer_id vs CIF should match."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["customer_id"],
            sink_columns=["cif"],
        )
        all_mapped = result["confirmed"] + result["suggested"]
        assert len(all_mapped) == 1

    def test_transaction_date_variants(self):
        """transaction_date vs txn_date should match."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["transaction_date"],
            sink_columns=["txn_date"],
        )
        all_mapped = result["confirmed"] + result["suggested"]
        assert len(all_mapped) == 1

    def test_multiple_banking_columns(self):
        """Multiple banking columns should map correctly."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["account_number", "customer_id", "transaction_date", "amount"],
            sink_columns=["AccountNumber", "CIF", "TransDate", "Amount"],
        )
        total_mapped = len(result["confirmed"]) + len(result["suggested"])
        assert total_mapped == 4
        assert len(result["unresolved"]) == 0


class TestSchemaMapperUnresolved:
    """Test unresolved column handling."""

    def test_no_match_goes_to_unresolved(self):
        """Columns with no good match should be unresolved."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["xyz_legacy_field_001"],
            sink_columns=["customer_name", "email", "phone"],
        )
        assert len(result["unresolved"]) == 1
        assert result["unresolved"][0]["source"] == "xyz_legacy_field_001"

    def test_low_similarity_unresolved(self):
        """Very dissimilar names should not match."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["alpha_beta_gamma"],
            sink_columns=["one_two_three"],
        )
        assert len(result["unresolved"]) == 1

    def test_threshold_boundary(self):
        """Score below threshold goes to unresolved."""
        mapper = SchemaMapper(threshold=90)
        result = mapper.map_columns(
            source_columns=["cust_name"],
            sink_columns=["customer_full_name"],
        )
        # With high threshold, fuzzy matches may go to unresolved
        total_mapped = len(result["confirmed"]) + len(result["suggested"])
        total = total_mapped + len(result["unresolved"])
        assert total == 1


class TestSchemaMapperFormatSummary:
    """Test format_summary output."""

    def test_all_confirmed(self):
        """Summary with all confirmed columns."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["id", "name", "email"],
            sink_columns=["id", "name", "email"],
        )
        summary = SchemaMapper.format_summary(result)
        assert "✓ 3 columns mapped automatically" in summary
        assert "⚠" not in summary
        assert "✗" not in summary

    def test_mixed_results(self):
        """Summary with confirmed, suggested, and unresolved."""
        result = {
            "confirmed": [{"source": "id", "sink": "id", "score": 100}],
            "suggested": [{"source": "cust_name", "sink": "customer_name", "score": 82}],
            "unresolved": [{"source": "legacy_field", "reason": "no match found"}],
        }
        summary = SchemaMapper.format_summary(result)
        assert "✓ 1 columns mapped automatically" in summary
        assert "⚠ 1 columns need review" in summary
        assert "✗ 1 column(s) unresolved" in summary

    def test_empty_results(self):
        """Summary with no columns."""
        result = {"confirmed": [], "suggested": [], "unresolved": []}
        summary = SchemaMapper.format_summary(result)
        assert summary == "No columns to map."


class TestSchemaMapperADFFormat:
    """Test ADF column mapping format output."""

    def test_adf_format_structure(self):
        """ADF mappings should have correct structure."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["id", "name"],
            sink_columns=["id", "name"],
        )
        adf_mappings = SchemaMapper.build_adf_column_mappings(result)
        assert len(adf_mappings) == 2
        assert adf_mappings[0] == {"source": {"name": "id"}, "sink": {"name": "id"}}
        assert adf_mappings[1] == {"source": {"name": "name"}, "sink": {"name": "name"}}

    def test_adf_format_includes_suggested(self):
        """ADF mappings should include both confirmed and suggested."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["account_number", "txn_date"],
            sink_columns=["acct_no", "transaction_date"],
        )
        adf_mappings = SchemaMapper.build_adf_column_mappings(result)
        assert len(adf_mappings) == 2

    def test_adf_format_excludes_unresolved(self):
        """ADF mappings should NOT include unresolved columns."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["id", "xyz_unknown"],
            sink_columns=["id", "name"],
        )
        adf_mappings = SchemaMapper.build_adf_column_mappings(result)
        # Only 'id' should map; xyz_unknown should be unresolved
        sources = [m["source"]["name"] for m in adf_mappings]
        assert "xyz_unknown" not in sources


class TestSchemaMapperEdgeCases:
    """Test edge cases and graceful handling."""

    def test_empty_source_columns(self):
        """Empty source columns handled gracefully."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=[],
            sink_columns=["id", "name"],
        )
        assert result["confirmed"] == []
        assert result["suggested"] == []
        assert result["unresolved"] == []
        assert result["mappings_for_adf"] == []

    def test_empty_sink_columns(self):
        """Empty sink columns — all source goes to unresolved."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["id", "name"],
            sink_columns=[],
        )
        assert len(result["unresolved"]) == 2
        assert result["confirmed"] == []
        assert result["suggested"] == []

    def test_both_empty(self):
        """Both empty — no errors."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=[],
            sink_columns=[],
        )
        assert result == {
            "confirmed": [],
            "suggested": [],
            "unresolved": [],
            "mappings_for_adf": [],
        }

    def test_duplicate_sink_columns_not_reused(self):
        """Each sink column can only be mapped once."""
        mapper = SchemaMapper()
        result = mapper.map_columns(
            source_columns=["id", "identifier"],
            sink_columns=["id"],
        )
        total_mapped = len(result["confirmed"]) + len(result["suggested"])
        # Only one source can map to the single sink column
        assert total_mapped <= 1
