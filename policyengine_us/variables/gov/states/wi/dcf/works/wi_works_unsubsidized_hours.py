from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    claims_co_resident_child,
    custodial_applicants,
    dependent_children,
    qualified_applicants,
    reported_values,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_has_parent_ids,
)


class wi_works_unsubsidized_hours(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wisconsin Works weekly hours of unsubsidized work"
    unit = "hour"
    definition_period = MONTH
    defined_for = StateCode.WI
    documentation = (
        "Usual weekly hours of the eligible custodial parent in a reported "
        "employment position this month. "
        "Without such a report, use the eligible parent with the fewest hours. "
        "W-2 places one parent at a time, "
        "and the agency can place the parent who works less, so that parent's "
        "hours set the Community Service Job payment. With positive weeks_worked, "
        "months explicitly marked false for wi_works_in_unsubsidized_employment "
        "have zero hours if all weeks fit in the remaining months. Those months "
        "use usual hours with all twelve answers, or share hours equally "
        "with partial answers. If weeks do not fit, use the annual average. "
        "Even twelve answers do not show how many usual hours are subsidized "
        "or when they change. People with both kinds of work or changing "
        "hours should report their unsubsidized weekly hours in this "
        "variable for each month. "
        "Zero weeks worked means not reported and keeps usual "
        "hours. Weeks that fill the months not marked false, give or take part "
        "of a week, keep them too in those months. "
        "Only without parent links do claimants count first, because "
        "own_children_in_household also counts adult children. Other custodial "
        "parents come next. A unit with none of "
        "these reads as zero hours."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/148/1/b",
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/07/7.4.1_Community_Service_Jobs_(CSJ).htm",
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/14/14.2.1_W-2_Placements_for_Two-Parent_Households_at_Application.htm",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        usual_hours = person("weekly_hours_worked_before_lsr", period.this_year)
        weeks = person("weeks_worked", period.this_year)
        averaged_hours = usual_hours * min_(weeks, WEEKS_IN_YEAR) / WEEKS_IN_YEAR
        hours = max_(0, where(weeks > 0, averaged_hours, usual_hours))
        # False may also mean subsidized work. Only redistribute weeks
        # when the entire job could fit outside the reported months.
        months = period.this_year.get_subperiods(MONTH)
        reports = np.stack(
            [
                reported_values(person, "wi_works_in_unsubsidized_employment", month)
                for month in months
            ]
        )
        excluded = np.equal(reports, False)
        complete = (excluded | np.equal(reports, True)).all(axis=0)
        available = MONTHS_IN_YEAR - excluded.sum(axis=0)
        capacity = WEEKS_IN_YEAR * available
        worked = weeks * MONTHS_IN_YEAR
        fits = (
            (weeks > 0)
            & (complete | (available < MONTHS_IN_YEAR))
            & (worked <= capacity)
        )
        active_hours = min_(usual_hours, usual_hours * worked / max_(capacity, 1))
        active_hours = where(complete, usual_hours, active_hours)
        adjusted = where(excluded[period.start.month - 1], 0, max_(0, active_hours))
        hours = where(fits, adjusted, hours)
        # weeks_worked is whole and a month has 52 / 12 weeks, so a job that
        # fills the remaining months can miss them by part of a week. Both
        # sides are in twelfths of a week.
        filled = (
            (weeks > 0)
            & (available < MONTHS_IN_YEAR)
            & (np.abs(worked - capacity) < MONTHS_IN_YEAR)
        )
        job_hours = where(excluded[period.start.month - 1], 0, max_(0, usual_hours))
        hours = where(filled, job_hours, hours)
        custodial = custodial_applicants(person, period, parameters)
        status = parameters.gov.dhs.immigration.qualified_noncitizen_status
        if status(period.this_year) is None:
            # The immigration test has no value for 1996 and earlier years, and
            # nobody could apply yet. Custody alone decides whose hours count.
            qualified_custodial = custodial
        else:
            qualified_custodial = custodial & qualified_applicants(person, period)
        children = dependent_children(person, period, parameters)
        custodial_claimant = qualified_custodial & claims_co_resident_child(
            person, period, children
        )
        parents = where(
            ~household_has_parent_ids(person, period.this_year)
            & spm_unit.project(spm_unit.any(custodial_claimant)),
            custodial_claimant,
            qualified_custodial,
        )
        placed = qualified_custodial & person("wi_works_in_employment_position", period)
        parents = where(spm_unit.project(spm_unit.any(placed)), placed, parents)
        fewest_hours = spm_unit.min(where(parents, hours, np.inf))
        return where(np.isfinite(fewest_hours), fewest_hours, 0)
