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
            return np.where(
                (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                rounded,
                arr64,
            )

        reported = _recover_cents(
            person("medicaid_ltss_reported_gross_earned_income", period)
        )
        use_annual = reported == -1
        if not use_annual.any():
            return np.maximum(reported, 0.0)
        year = period.this_year
        state = person.household("state_code", period)
        is_indiana = state == state.possible_values.IN
        sources = parameters(year).gov.ssa.ssi.income.sources.earned
        # Compute both unfloored (SSI / GA PAMMS § 2415 / TX MEPD § E-6200,
        # where verified self-employment losses offset wages) and separately
        # floored (Indiana Medicaid Policy Manual § 3410.15) component sums.
        raw_component_total = np.zeros_like(reported, dtype=np.float64)
        in_component_total = np.zeros_like(reported, dtype=np.float64)
        for source in sources:
            val = _recover_cents(person(source, year))
            raw_component_total = raw_component_total + val
            in_component_total = in_component_total + np.maximum(val, 0.0)
        if "employment_income" in sources:
            wages = np.maximum(_recover_cents(person("employment_income", year)), 0.0)
            pretax_premiums = np.maximum(
                _recover_cents(person("pre_tax_health_insurance_premiums", year)), 0.0
            )
            pretax_offset = np.minimum(wages, pretax_premiums)
            raw_component_total = raw_component_total - pretax_offset
            in_component_total = np.maximum(in_component_total - pretax_offset, 0.0)
        ssi_earned_raw = np.asarray(person("ssi_earned_income", year), dtype=np.float32)
        ssi_earned = _recover_cents(ssi_earned_raw)
        # Replicate ssi_earned_income's exact float32 formula so ordinary
        # float32 accumulation error across annual components is never mistaken
        # for an explicit override, while even a 1-cent explicit positive
        # override is honored without clobbering co-simulated people.
        computed_earned_f32 = np.asarray(add(person, year, sources), dtype=np.float32)
        if "employment_income" in sources:
            wages_f32 = np.maximum(
                np.asarray(person("employment_income", year), dtype=np.float32),
                np.float32(0.0),
            )
            pretax_f32 = np.maximum(
                np.asarray(
                    person("pre_tax_health_insurance_premiums", year), dtype=np.float32
                ),
                np.float32(0.0),
            )
            computed_earned_f32 = np.asarray(
                computed_earned_f32 - np.minimum(wages_f32, pretax_f32),
                dtype=np.float32,
            )
        use_override = (ssi_earned_raw > np.float32(0.0)) & (
            ssi_earned_raw != computed_earned_f32
        )
        component_total = np.where(is_indiana, in_component_total, raw_component_total)
        annual_total = np.where(use_override, ssi_earned, component_total)
        annual_default = np.maximum(annual_total / float(MONTHS_IN_YEAR), 0.0)
        return where(use_annual, annual_default, np.maximum(reported, 0.0))
