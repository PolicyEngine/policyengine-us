from policyengine_us.model_api import *


class or_ctc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oregon Child Tax Credit"
    unit = USD
    definition_period = YEAR
    reference = "https://olis.oregonlegislature.gov/liz/2023R1/Downloads/MeasureDocument/HB3235/Enrolled"
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["or"].tax.income.credits.ctc
        # HB 3235 (2023) Section 11 limits the credit to tax years
        # beginning before January 1, 2029.
        if not p.in_effect:
            return 0
        person = tax_unit.members
        age = person("age", period)
        # ORS 315.273(1)-(2) requires a qualifying child under IRC 152(c)
        # without a citizenship or identification test.
        qualifying_child = person("is_irs_qualifying_child", period)
        age_eligible = age < p.ineligible_age
        # HB 3235 (2023) section 2 counts dependents as defined in IRC 152(a),
        # disregarding only 152(b)(3), so IRC 152(b)(1) applies: a return on
        # which the filer (or, if joint, either spouse) can be claimed as a
        # dependent has no dependents.
        dependent_filer = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        eligible = age_eligible & qualifying_child & ~dependent_filer
        count_eligible = tax_unit.sum(eligible)
        # Cap the number of qualifying dependents.
        capped_count_eligible = min_(count_eligible, p.child_limit)
        # Get maximum credit amount.
        max_credit = p.amount * capped_count_eligible
        # ORS 315.273(3)-(4): reduce the credit over the phase-out range of
        # the qualifying income limit.
        qualifying_income = tax_unit("or_ctc_qualifying_income", period)
        excess_income = max_(qualifying_income - p.reduction.start, 0)
        percent_reduction = min_(excess_income / p.reduction.width, 1)
        # ORS 315.273(3)(c) excludes married taxpayers filing separately.
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        return where(separate, 0, max_credit * (1 - percent_reduction))
