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
        # Get age and dependent status of all people in the tax unit.
        person = tax_unit.members
        age = person("age", period)
        dependent = person("is_tax_unit_dependent", period)
        # Get the number of qualifying dependents in the tax unit.
        age_eligible = age < p.ineligible_age
        # HB 3235 (2023) section 2 counts dependents as defined in IRC 152(a),
        # disregarding only 152(b)(3), so IRC 152(b)(1) applies: a return on
        # which the filer (or, if joint, either spouse) can be claimed as a
        # dependent has no dependents.
        dependent_filer = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        eligible = age_eligible & dependent & ~dependent_filer
        count_eligible = tax_unit.sum(eligible)
        # Cap the number of qualifying dependents.
        capped_count_eligible = min_(count_eligible, p.child_limit)
        # Get maximum credit amount.
        max_credit = p.amount * capped_count_eligible
        # Oregon Kids Credit worksheet, lines 1–2: add back the Schedule 1-A subtractions.
        or_agi = tax_unit("or_agi", period)
        schedule_1a = max_(0, tax_unit("or_schedule_1a_subtractions", period))
        excess_income = max_(or_agi + schedule_1a - p.reduction.start, 0)
        percent_reduction = min_(excess_income / p.reduction.width, 1)
        # Return reduced amount.
        return max_credit * (1 - percent_reduction)
