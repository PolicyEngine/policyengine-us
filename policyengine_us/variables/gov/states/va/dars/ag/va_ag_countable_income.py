from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    ssi_before_combined_limit,
)
from policyengine_us.variables.gov.states._spouses import state_couple_total
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)


class va_ag_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Virginia Auxiliary Grant countable income"
    definition_period = MONTH
    unit = USD
    # PDF pages 34-35, 123, 126-128, 369-374, 439
    reference = "https://townhall.virginia.gov/l/GetFile.cfm?File=C:%5CTownHall%5Cdocroot%5CGuidanceDocs%5C262%5CGDoc_DARS_5346_v2.pdf#page=34"
    documentation = """
    SSI recipients use SSA's net countable income plus the SSI payment. After
    the initial month each spouse in care is a separate case and a spouse's
    income is not deemed.
    """

    def formula(person, period, parameters):
        # Chapter B section 6 tests co-residence at the first moment of the
        # application month; subsequent placement in separate facilities does
        # not end the joint initial-month budget recorded by this input.
        joint = (
            state_couple_total(
                person,
                period.this_year,
                person("va_ag_is_joint_initial_month", period).astype(int),
            )
            == 2
        )
        # NOTE: AG Manual Chapter H's exclusion list (p. 370) does not name the
        # SSI student earned income exclusion, while Chapter D (p. 123)
        # requires SSI policy; the model keeps the SSI exclusion.
        earned = max_(
            person("ssi_earned_income", period)
            - person("ssi_blind_or_disabled_working_student_exclusion", period),
            0,
        )
        # Chapter I section 24.1.1 excludes interest and dividends earned on
        # countable resources, as SSI does (20 CFR 416.1124(c)(22)), so
        # ssi_unearned_income leaves them out. Section 24.1.2 counts interest
        # on some excluded resources, which the inputs do not identify.
        unearned = max_(person("ssi_unearned_income", period), 0)
        earned = where(
            joint, state_couple_total(person, period.this_year, earned), earned
        )
        unearned = where(
            joint, state_couple_total(person, period.this_year, unearned), unearned
        )
        non_ssi_countable = (
            _apply_ssi_exclusions(
                earned * MONTHS_IN_YEAR, unearned * MONTHS_IN_YEAR, parameters, period
            )
            / MONTHS_IN_YEAR
        )
        non_ssi_countable = where(joint, non_ssi_countable / 2, non_ssi_countable)
        ssi = ssi_before_combined_limit(person, period, "ssi")
        # Chapter D uses SSA's verified net income for current SSI recipients;
        # non-SSI institutional recipients have individual income budgets.
        # NOTE: in the entry month of a resident whose spouse stays home, SSA
        # still deems the spouse's income and Chapter D uses SSA's amounts,
        # although Chapter B section 6 makes the assistance unit the applicant
        # only.
        countable = where(
            ssi > 0,
            ssi_before_combined_limit(person, period, "ssi_countable_income_monthly")
            + ssi,
            non_ssi_countable,
        )
        exclusions = max_(person("va_ag_allowable_income_exclusions", period), 0)
        return max_(countable - exclusions, 0)
