from policyengine_us.model_api import *


class oh_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/2/16/5180$2-16-03_20220227.pdf",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/6/1/5180$6-1-03_20260801.pdf",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.oh.dcy.ccap.income
        person = spm_unit.members
        receives_ssi = person("ssi", period) > 0
        is_excluded_minor_student = (
            (person("age", period.this_year) < p.countable_income.minor_age_limit)
            & person("is_full_time_student", period.this_year)
            & ~person("is_parent", period.this_year)
        )
        exclude_earnings = receives_ssi | is_excluded_minor_student
        # OAC 5180:6-1-03(J)(1)-(2): drop cents from ordinary monthly
        # income. Keep annual business estimates separate because (M)(2)(b)
        # allocates them over the year, which can produce fractional dollars.
        earned = p.countable_income.earned_sources
        businesses = [
            source for source in earned if source in p.countable_income.net_loss_sources
        ]
        ordinary_sources = [
            source for source in p.countable_income.sources if source not in businesses
        ]
        ordinary_earnings = [source for source in earned if source not in businesses]
        ordinary = add(spm_unit, period, ordinary_sources)
        excluded = spm_unit.sum(
            add(person, period, ordinary_earnings) * exclude_earnings
        )
        # (D)(4)(a) disallows losses separately for each person and source.
        losses = sum(
            min_(person(source, period), 0)
            for source in p.countable_income.net_loss_sources
            if source not in businesses
        )
        monthly = np.trunc(ordinary - excluded - spm_unit.sum(losses))
        business_income = sum(max_(person(source, period), 0) for source in businesses)
        return monthly + spm_unit.sum(where(exclude_earnings, 0, business_income))
