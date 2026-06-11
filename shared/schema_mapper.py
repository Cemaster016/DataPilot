"""
Fuzzy Schema Mapper with Three-Tier Confidence Model.

Maps source columns to sink columns using fuzzy string matching
with three confidence tiers:
- Confirmed (score >= 95): Exact or near-exact matches, auto-mapped
- Suggested (score 75-94): Fuzzy matches that need engineer review
- Unresolved (score < 75): No confident match found

Features:
- FuzzyWuzzy token_sort_ratio for intelligent matching
- Column name normalization (case, spaces, underscores, hyphens)
- Common banking column name variant handling
- ADF-compatible column mapping output format
- Human-readable summary generation for Copilot Studio responses

Example usage:
    >>> mapper = SchemaMapper()
    >>> result = mapper.map_columns(
    ...     source_columns=["account_number", "txn_date", "amount"],
    ...     sink_columns=["AccountNumber", "TransactionDate", "Amount"]
    ... )
    >>> print(result["confirmed"])
    [{"source": "account_number", "sink": "AccountNumber", "score": 98}]
"""

import re
from typing import Optional

from fuzzywuzzy import fuzz


# Common column name variants in banking/finance domains
KNOWN_VARIANTS = {
    "account_number": ["accountnumber", "acct_no", "account_num", "acctno", "acctnum"],
    "customer_id": ["customerid", "cif", "cif_id", "custid", "cust_id", "customer_no"],
    "transaction_date": ["transdate", "txn_date", "txn_dt", "trans_date", "transactiondate"],
    "transaction_id": ["transactionid", "txn_id", "trans_id", "txnid"],
    "branch_code": ["branchcode", "branch_id", "branchid", "branch_no"],
    "balance": ["bal", "account_balance", "acct_bal", "current_balance"],
    "amount": ["amt", "transaction_amount", "txn_amt", "trans_amount"],
    "currency": ["ccy", "currency_code", "curr_code"],
    "first_name": ["firstname", "fname", "first_nm"],
    "last_name": ["lastname", "lname", "last_nm", "surname"],
    "phone_number": ["phonenumber", "phone", "mobile", "mobile_no", "phone_no"],
    "email_address": ["emailaddress", "email", "email_id"],
    "date_of_birth": ["dateofbirth", "dob", "birth_date", "birthdate"],
    "created_date": ["createddate", "create_date", "created_at", "createdat"],
    "modified_date": ["modifieddate", "updated_date", "updated_at", "updatedat"],
}


class SchemaMapper:
    """
    Fuzzy schema mapper with three-tier confidence model.

    Maps source columns to sink columns using fuzzy string matching
    and domain-specific variant knowledge for banking column names.

    Confidence Tiers:
        - Confirmed (>= 95): Auto-mapped without review
        - Suggested (75-94): Mapped but flagged for review
        - Unresolved (< 75): No match found, requires manual mapping

    Args:
        threshold: Minimum score to consider a match (default 75).
    """

    def __init__(self, threshold: int = 75):
        """
        Initialize the schema mapper.

        Args:
            threshold: Minimum fuzzy match score to include in suggestions.
                       Defaults to 75. Can be overridden per call.
        """
        self.threshold = threshold

    @staticmethod
    def _normalize(column_name: str) -> str:
        """
        Normalize a column name for comparison.

        Applies: lowercase, strip whitespace, remove underscores and hyphens.

        Args:
            column_name: Raw column name.

        Returns:
            Normalized column name string.
        """
        normalized = column_name.lower().strip()
        normalized = re.sub(r"[_\-\s]+", "", normalized)
        return normalized

    @staticmethod
    def _check_known_variants(source_normalized: str, sink_normalized: str) -> Optional[int]:
        """
        Check if two normalized column names are known variants of each other.

        Args:
            source_normalized: Normalized source column name.
            sink_normalized: Normalized sink column name.

        Returns:
            Score of 96 if they are known variants, None otherwise.
        """
        for canonical, variants in KNOWN_VARIANTS.items():
            canonical_norm = SchemaMapper._normalize(canonical)
            all_forms = [canonical_norm] + [SchemaMapper._normalize(v) for v in variants]

            if source_normalized in all_forms and sink_normalized in all_forms:
                return 96

        return None

    def map_columns(
        self,
        source_columns: list[str],
        sink_columns: list[str],
        threshold: Optional[int] = None,
    ) -> dict:
        """
        Map source columns to sink columns using fuzzy matching.

        Uses a combination of exact matching, known variant matching,
        and fuzzy string matching (token_sort_ratio) to find the best
        mapping between source and sink columns.

        Args:
            source_columns: List of source column names.
            sink_columns: List of sink column names.
            threshold: Minimum score for a match (overrides instance default).

        Returns:
            Dictionary with four keys:
            - confirmed: List of high-confidence mappings (score >= 95)
            - suggested: List of medium-confidence mappings (75-94)
            - unresolved: List of source columns with no match
            - mappings_for_adf: ADF-format mappings for confirmed + suggested

        Example:
            >>> mapper = SchemaMapper()
            >>> result = mapper.map_columns(
            ...     ["account_number", "txn_date"],
            ...     ["AccountNumber", "TransactionDate"]
            ... )
        """
        if threshold is None:
            threshold = self.threshold

        confirmed = []
        suggested = []
        unresolved = []
        used_sinks = set()

        for source_col in source_columns:
            source_norm = self._normalize(source_col)
            best_match = None
            best_score = 0
            best_sink = None
            match_reason = "fuzzy match"

            for sink_col in sink_columns:
                if sink_col in used_sinks:
                    continue

                sink_norm = self._normalize(sink_col)

                # Exact match after normalization
                if source_norm == sink_norm:
                    best_match = sink_col
                    best_score = 100
                    match_reason = "exact match"
                    break

                # Known variant match
                variant_score = self._check_known_variants(source_norm, sink_norm)
                if variant_score and variant_score > best_score:
                    best_match = sink_col
                    best_score = variant_score
                    match_reason = "known variant"
                    continue

                # Fuzzy match
                score = fuzz.token_sort_ratio(source_norm, sink_norm)
                if score > best_score:
                    best_score = score
                    best_match = sink_col
                    match_reason = "fuzzy match"

            if best_match and best_score >= 95:
                confirmed.append({
                    "source": source_col,
                    "sink": best_match,
                    "score": best_score,
                })
                used_sinks.add(best_match)
            elif best_match and best_score >= threshold:
                suggested.append({
                    "source": source_col,
                    "sink": best_match,
                    "score": best_score,
                    "reason": match_reason,
                })
                used_sinks.add(best_match)
            else:
                unresolved.append({
                    "source": source_col,
                    "reason": "no match found"
                    if best_score < threshold
                    else f"best match '{best_match}' scored {best_score}",
                })

        # Build ADF-format mappings
        mappings_for_adf = []
        for mapping in confirmed + suggested:
            mappings_for_adf.append({
                "source": {"name": mapping["source"]},
                "sink": {"name": mapping["sink"]},
            })

        return {
            "confirmed": confirmed,
            "suggested": suggested,
            "unresolved": unresolved,
            "mappings_for_adf": mappings_for_adf,
        }

    @staticmethod
    def format_summary(mapping_result: dict) -> str:
        """
        Generate a human-readable summary of mapping results.

        Suitable for display in Copilot Studio / Teams responses.

        Args:
            mapping_result: Output from map_columns().

        Returns:
            Formatted string summary with emoji indicators.

        Example output:
            "✓ 12 columns mapped automatically
             ⚠ 3 columns need review: [txn_ref_no, value_dt, cust_code]
             ✗ 1 column unresolved: [legacy_field] — no match found"
        """
        confirmed_count = len(mapping_result.get("confirmed", []))
        suggested = mapping_result.get("suggested", [])
        unresolved_list = mapping_result.get("unresolved", [])

        lines = []

        total_mapped = confirmed_count + len(suggested)
        if total_mapped > 0:
            lines.append(f"✓ {confirmed_count} columns mapped automatically")

        if suggested:
            names = [s["source"] for s in suggested]
            lines.append(f"⚠ {len(suggested)} columns need review: [{', '.join(names)}]")

        if unresolved_list:
            names = [u["source"] for u in unresolved_list]
            lines.append(f"✗ {len(unresolved_list)} column(s) unresolved: [{', '.join(names)}] — no match found")

        if not lines:
            return "No columns to map."

        return "\n".join(lines)

    @staticmethod
    def build_adf_column_mappings(mapping_result: dict) -> list[dict]:
        """
        Extract ADF-format column mappings from mapping results.

        Returns only confirmed and suggested mappings formatted for
        use in ADF Copy Activity translator configuration.

        Args:
            mapping_result: Output from map_columns().

        Returns:
            List of ADF column mapping dicts:
            [{"source": {"name": "col"}, "sink": {"name": "col"}}]
        """
        return mapping_result.get("mappings_for_adf", [])
