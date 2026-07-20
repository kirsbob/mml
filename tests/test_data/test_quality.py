from __future__ import annotations

from src.data.quality import FieldQuality, QualityReport
from src.data.validator import ValidationIssue, ValidationResult


class TestQualityReport:
    def test_build_empty(self) -> None:
        report = QualityReport.build("fund", "test", 0, [])
        assert report.total_records == 0
        assert report.pass_rate == 0.0

    def test_build_all_valid(self) -> None:
        results = [ValidationResult(passed=True), ValidationResult(passed=True)]
        report = QualityReport.build("fund", "test", 2, results)
        assert report.valid_records == 2
        assert report.invalid_records == 0
        assert report.pass_rate == 100.0

    def test_build_with_issues(self) -> None:
        results = [
            ValidationResult(
                passed=False,
                issues=[ValidationIssue(field="code", severity="error", message="required", value="")],
            ),
            ValidationResult(passed=True),
        ]
        report = QualityReport.build("fund", "test", 2, results)
        assert report.valid_records == 1
        assert report.invalid_records == 1
        assert report.pass_rate == 50.0

    def test_field_stats(self) -> None:
        results = [
            ValidationResult(
                passed=False,
                issues=[
                    ValidationIssue(field="code", severity="error", message="missing"),
                    ValidationIssue(field="name", severity="warning", message="long"),
                ],
            ),
        ]
        report = QualityReport.build("fund", "test", 1, results)
        assert "code" in report.fields
        assert report.fields["code"].errors == 1
        assert "name" in report.fields
        assert report.fields["name"].warnings == 1

    def test_summary_output(self) -> None:
        results = [ValidationResult(passed=True), ValidationResult(passed=False, issues=[ValidationIssue(field="x", severity="error", message="err")])]
        report = QualityReport.build("nav", "akshare", 2, results)
        summary = report.summary()
        assert "Quality Report: nav" in summary
        assert "Valid: 1" in summary
        assert "Invalid: 1" in summary

    def test_with_normalizations(self) -> None:
        results = [ValidationResult(passed=True)]
        normalizations = [{"name": True, "fund_type": False}]
        report = QualityReport.build("fund", "test", 1, results, normalizations)
        assert report.fields["name"].normalized == 1
        assert report.fields["fund_type"].normalized == 0

    def test_timestamp_auto(self) -> None:
        report = QualityReport.build("fund", "test", 0, [])
        assert report.timestamp is not None
