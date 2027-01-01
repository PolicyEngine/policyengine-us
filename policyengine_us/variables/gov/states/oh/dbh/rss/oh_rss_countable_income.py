from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_need_based_pension import (
    ssi_need_based_pension,
)


class oh_rss_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Ohio RSS countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-5-01",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-3-03.2",
    )

    def formula(person, period, parameters):
        # RSS does not deem income from an ineligible spouse or parent.
        eligible = person("oh_rss_eligible", period)
        couple = _ssi_couple_total(person, period.this_year, eligible.astype(int)) == 2
        earned = max_(
            person("ssi_earned_income", period)
            - person("ssi_blind_or_disabled_working_student_exclusion_monthly", period),
            0,
        )
        # 5160:1-3-03.2(D)(2)(v) excludes interest and dividends, as SSI does
        # (20 CFR 416.1124(c)(22)), so ssi_unearned_income leaves them out.
        unearned = max_(person("ssi_unearned_income", period), 0)
        earned = where(
            couple, _ssi_couple_total(person, period.this_year, earned), earned
        )
        unearned = where(
            couple, _ssi_couple_total(person, period.this_year, unearned), unearned
        )
        # NOTE: SSI's joint-claim test reads only aged, blind or disabled
        # status, so a spouse who declines SSI is still budgeted jointly
        # (#10138).
        federal_ssi = person("ssi", period)
        federal_ssi = where(
            couple,
            _ssi_couple_total(person, period.this_year, federal_ssi),
            federal_ssi,
        )
        # Ohio applies the same $20 general, $65 earned and one-half earned
        # income exclusions (5160:1-3-03.2(D)(2)(l), (E)(5), (E)(7)), so the SSI
        # exclusion parameters are used and an SSI reform carries over to RSS.
        # They apply once per couple. SSI is needs-based income and does not
        # receive the general $20 disregard (D)(2)(l), except from August 2016
        # through May 2018, when 5160:1-5-01(E)(6) had no exception for SSI.
        # (D)(2)(l) also denies the $20 exclusion to federally funded VA
        # pensions based on need under 20 CFR 416.1124(c)(12).
        covers_ssi = parameters(
            period
        ).gov.states.oh.dbh.rss.general_exclusion_covers_ssi
        pension = ssi_need_based_pension(person, period)
        pension = where(
            couple, _ssi_couple_total(person, period.this_year, pension), pension
        )
        # From August 2016 through May 2018 the $20 covered need-based SSI as well.
        pension = where(covers_ssi, 0, pension)
        ssi_with_exclusion = where(covers_ssi, federal_ssi, 0)
        countable = (
            _apply_ssi_exclusions(
                earned * MONTHS_IN_YEAR,
                (unearned - pension + ssi_with_exclusion) * MONTHS_IN_YEAR,
                parameters,
                period,
            )
            / MONTHS_IN_YEAR
            + federal_ssi
            + pension
            - ssi_with_exclusion
        )
        # NOTE: 5160:1-5-01(E)(2) determines a couple's eligibility
        # "collectively, utilizing the appropriate couple income standard as
        # defined in rule 5160:1-3-03.5", and 5160:1-3-03.5(B)(2) defines that
        # standard as "the current supplemental security income (SSI) benefit
        # rate for a couple". Read literally, a couple whose only income is SSI
        # would be at that standard and ineligible under (E)(4)(b). Ohio
        # publishes only the RSS income standard of 5160:1-5-01(B)(2), so the
        # model compares pooled countable income with twice the RSS income
        # standard, which pays each spouse the RSS income standard less half
        # the pooled income. When only one spouse qualifies, (E)(3) uses "the
        # appropriate individual income standard as defined in rule
        # 5160:1-3-03.5", the SSI individual rate. The model compares that
        # spouse's own countable income with the RSS income standard instead.
        return where(couple, countable / 2, countable)
