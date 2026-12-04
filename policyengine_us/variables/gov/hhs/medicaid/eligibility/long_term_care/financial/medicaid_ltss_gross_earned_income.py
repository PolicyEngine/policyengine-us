from policyengine_us.model_api import *


class medicaid_ltss_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS gross monthly earned income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Each person's own monthly work income before Medicaid LTSS income "
        "exclusions or qualified income trust deposits. Defaults to one "
        "twelfth of the existing gross SSI earned-income sources, which "
        "include wages and self-employment income without SSI exclusions "
        "or spousal deeming. A nonnegative "
        "medicaid_ltss_reported_gross_earned_income supplies the actual "
        "month's amount for that person, including work income outside "
        "those sources. Unspecified people retain the annual-source "
        "default independently of other people's monthly reports. Each "
        "spouse reports their own income; the model combines it when "
        "couple budgeting applies."
    )
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=6"

    def formula(person, period, parameters):
        def _recover_cents(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(np.abs(arr64 - rounded) <= half_ulp * 1.01, rounded, arr64)

        reported = _recover_cents(
            person("medicaid_ltss_reported_gross_earned_income", period)
        )
        use_annual = reported == -1
        if not use_annual.any():
            return np.maximum(reported, 0.0)
        year = period.this_year
        sources = parameters(year).gov.ssa.ssi.income.sources.earned
        # Floor each annual earned-income source separately at zero so a
        # self-employment business loss cannot offset W-2 wages
        # (20 CFR 416.1110(b); Indiana Medicaid Policy Manual § 3410.15).
        annual_total = np.zeros_like(reported, dtype=np.float64)
        for source in sources:
            annual_total = annual_total + np.maximum(
                _recover_cents(person(source, year)), 0.0
            )
        if "employment_income" in sources:
            wages = np.maximum(_recover_cents(person("employment_income", year)), 0.0)
            pretax_premiums = np.maximum(
                _recover_cents(person("pre_tax_health_insurance_premiums", year)), 0.0
            )
            annual_total = np.maximum(
                annual_total - np.minimum(wages, pretax_premiums), 0.0
            )
        annual_default = np.maximum(annual_total / float(MONTHS_IN_YEAR), 0.0)
        return where(use_annual, annual_default, np.maximum(reported, 0.0))
