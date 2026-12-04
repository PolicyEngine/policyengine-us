from policyengine_us.model_api import *


class medicaid_ltss_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS gross monthly unearned income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Each person's own monthly unearned income before Medicaid LTSS "
        "income exclusions or qualified income trust deposits. Defaults "
        "to one twelfth of the existing gross SSI unearned-income sources, "
        "including pensions and Social Security, without SSI exclusions "
        "or spousal deeming. A nonnegative "
        "medicaid_ltss_reported_gross_unearned_income supplies the actual "
        "month's amount for that person. Unspecified people retain the "
        "annual-source default independently of other people's monthly "
        "reports. Each spouse reports their own income; the model "
        "combines it when couple budgeting applies. Because PolicyEngine "
        "Core stores currency inputs in float32, annual inputs exceeding "
        "$131,072 lose sub-cent precision before division by 12; supply "
        "medicaid_ltss_reported_gross_unearned_income directly for exact "
        "monthly cent boundaries at high income levels."
    )
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=6"

    def formula(person, period, parameters):
        def _recover_cents(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(
                (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                rounded,
                arr64,
            )

        reported = _recover_cents(
            person("medicaid_ltss_reported_gross_unearned_income", period)
        )
        use_annual = reported == -1
        if not use_annual.any():
            return np.maximum(reported, 0.0)
        year = period.this_year
        sources = parameters(year).gov.ssa.ssi.income.sources.unearned
        component_total = np.zeros_like(reported, dtype=np.float64)
        for source in sources:
            component_total = component_total + _recover_cents(person(source, year))
        ssi_unearned_raw = np.asarray(
            person("ssi_unearned_income", year), dtype=np.float32
        )
        ssi_unearned = _recover_cents(ssi_unearned_raw)
        # Honor explicit positive ssi_unearned_income overrides while using
        # the exact float64 sum of annual components when they agree within
        # float32 ULP (or when another person's simulation-level override
        # leaves this person's ssi_unearned_income slot at its default 0).
        tol = np.maximum(
            1e-5,
            2.0
            * np.spacing(
                np.maximum(
                    np.abs(ssi_unearned_raw),
                    np.abs(np.asarray(component_total, dtype=np.float32)),
                )
            ).astype(np.float64),
        )
        use_override = (ssi_unearned > 0.0) & (
            np.abs(ssi_unearned - component_total) > tol
        )
        annual_total = np.where(use_override, ssi_unearned, component_total)
        annual_default = np.maximum(annual_total / float(MONTHS_IN_YEAR), 0.0)
        return where(use_annual, annual_default, np.maximum(reported, 0.0))
