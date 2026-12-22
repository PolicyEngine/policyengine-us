import re

from policyengine_us.model_api import REPO


STATE_VARIABLES_ROOT = REPO / "variables" / "gov" / "states"
REFORMS_ROOT = REPO / "reforms"


REVIEWED_APPLIED_CREDIT_EXTERNAL_REFERENCES = {
    "de_non_refundable_eitc": {
        "variables/gov/states/de/tax/income/credits/eitc/de_eitc.py",
        "variables/gov/states/de/tax/income/credits/eitc/refundability_calculation/de_income_tax_if_claiming_non_refundable_eitc.py",
    },
    "ar_additional_tax_credit_for_qualified_individuals": {
        # Checked only via has_input_for_period to detect caller overrides
        # before comparing regular vs low-income or joint vs separate paths.
        "variables/gov/states/ar/tax/income/ar_files_separately.py",
        "variables/gov/states/ar/tax/income/ar_uses_low_income_tax_tables.py",
    },
    "ar_personal_credits": {
        # Checked only when the caller explicitly inputs ar_personal_credits
        # to infer required 65 Special retirement exemption waivers.
        "variables/gov/states/ar/tax/income/exemptions/ar_claims_retirement_or_disability_benefits_exemption_person.py",
    },
    "az_dependent_tax_credit": {
        # Arizona refundable dependent credit contrib reform references
        # "az_dependent_tax_credit" only as the ordering key for
        # state_non_refundable_credit_limit; it reads the pre-ordering
        # az_dependent_tax_credit_potential for the value, not the applied
        # credit.
        "reforms/states/az/dependent_credit/az_dependent_credit_reform.py",
    },
    "ga_ctc": {
        # Georgia refundable CTC contrib reform references "ga_ctc" only as the
        # ordering key for state_non_refundable_credit_limit; it reads the
        # pre-ordering ga_ctc_potential for the value, not the applied credit.
        "reforms/states/ga/ctc/ga_ctc_reform.py",
    },
    "ky_personal_tax_credits": {
        "variables/gov/states/ky/tax/income/credits/family_size_credit/ky_family_size_tax_credit_potential.py",
    },
    "la_non_refundable_cdcc": {
        "variables/gov/states/la/tax/income/credits/school_readiness/la_school_readiness_tax_credit.py",
    },
    "md_non_refundable_eitc": {
        "variables/gov/states/md/tax/income/credits/eitc/md_eitc.py",
    },
    "ny_household_credit": {
        "reforms/states/ny/wftc/ny_working_families_tax_credit.py",
        "variables/gov/states/ny/tax/income/credits/ny_eitc.py",
        # ny_itemizes compares the applied credit across its two branches:
        # ny_eitc subtracts the applied credit, so the New York EITC can
        # differ between the choices only where the applied credit does.
        "variables/gov/states/ny/tax/income/taxable_income/deductions/itemized/ny_itemizes.py",
    },
    "oh_eitc": {
        "reforms/states/oh/eitc/oh_refundable_eitc_reform.py",
    },
    "sc_cdcc": {
        "reforms/states/sc/h3492/sc_h3492_eitc_refundable.py",
    },
    "sc_eitc": {
        "reforms/states/sc/child_poverty_eitc/sc_fully_refundable_eitc_reform.py",
    },
    "sc_two_wage_earner_credit": {
        "reforms/states/sc/h3492/sc_h3492_eitc_refundable.py",
    },
    "ut_at_home_parent_credit": {
        "reforms/states/ut/ut_refundable_eitc.py",
    },
    "ut_ctc": {
        "reforms/states/ut/ut_refundable_eitc.py",
    },
    "ut_eitc": {
        "reforms/states/ut/child_poverty_eitc/ut_fully_refundable_eitc_reform.py",
    },
    "ut_retirement_credit": {
        "reforms/states/ut/ut_refundable_eitc.py",
    },
    "ut_ss_benefits_credit": {
        "reforms/states/ut/ut_refundable_eitc.py",
    },
    "va_non_refundable_eitc": {
        "variables/gov/states/va/tax/income/credits/eitc/refundability_calculation/va_income_tax_if_claiming_non_refundable_eitc.py",
        "variables/gov/states/va/tax/income/credits/eitc/va_eitc.py",
    },
}


def applied_credit_variable_definitions() -> dict[str, str]:
    definitions = {}

    assert STATE_VARIABLES_ROOT.exists(), (
        f"Expected state variables root to exist: {STATE_VARIABLES_ROOT}"
    )

    for file_name in STATE_VARIABLES_ROOT.glob("**/*.py"):
        source = file_name.read_text()
        if "applied_state_non_refundable_credit(" not in source:
            continue

        class_match = re.search(r"class\s+([a-z0-9_]+)\(Variable\):", source)
        if class_match is None:
            continue
        definitions[class_match.group(1)] = file_name.relative_to(REPO).as_posix()

    assert definitions, "Expected to discover at least one applied credit variable"
    return definitions


def is_internal_reform_reference(file_name, variable_name: str) -> bool:
    source = file_name.read_text()
    return (
        re.search(rf"class\s+{re.escape(variable_name)}\(Variable\):", source)
        is not None
        or re.search(
            rf"neutralize_variable\([\"']{re.escape(variable_name)}[\"']\)",
            source,
        )
        is not None
    )


def string_literal_references(variable_name: str) -> set[str]:
    pattern = re.compile(rf"[\"']{re.escape(variable_name)}[\"']")
    references = set()

    for root in (STATE_VARIABLES_ROOT, REFORMS_ROOT):
        for file_name in root.glob("**/*.py"):
            source = file_name.read_text()
            if not pattern.search(source):
                continue
            if root == REFORMS_ROOT and is_internal_reform_reference(
                file_name, variable_name
            ):
                continue
            references.add(file_name.relative_to(REPO).as_posix())

    return references


def test_applied_credit_downstream_consumers_are_reviewed():
    mismatches = []

    for variable_name, defining_file in sorted(
        applied_credit_variable_definitions().items()
    ):
        actual_external_references = string_literal_references(variable_name) - {
            defining_file
        }
        expected_external_references = REVIEWED_APPLIED_CREDIT_EXTERNAL_REFERENCES.get(
            variable_name, set()
        )

        if actual_external_references != expected_external_references:
            mismatches.append(
                "\n".join(
                    [
                        f"{variable_name}:",
                        f"  expected: {sorted(expected_external_references)}",
                        f"  actual:   {sorted(actual_external_references)}",
                    ]
                )
            )

    assert not mismatches, (
        "Applied state nonrefundable credit variables gained new downstream "
        "consumers or no longer match the reviewed set. If a form or statute "
        "needs the pre-ordering amount, add a *_potential variable consumer "
        "instead of reading the applied credit. Details:\n\n" + "\n\n".join(mismatches)
    )
