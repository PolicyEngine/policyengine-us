from policyengine_us.model_api import *


class ut_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Utah CCAP activity eligible"
    documentation = (
        "Whether the parents work enough hours, each at the federal minimum wage or "
        "more, or meet the approved-activity test. A blank weeks_worked counts as "
        "52 weeks, so enter the weeks of a parent who worked only part of the year."
    )
    definition_period = MONTH
    defined_for = StateCode.UT
    reference = (
        "https://rules.utah.gov/wp-content/uploads/b20251101.pdf#page=65",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/300_Participation_Requirements/330-2_ESCC_Participation.htm",
        "https://rules.utah.gov/wp-content/uploads/uac20_01.pdf#page=280",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.eligibility
        person = spm_unit.members
        # R986-700-709 applies its work requirements to the CC client
        # identified by ut_ccap_is_client per R986-700-702(2), including
        # foster parents, who are subject to the same work requirements as
        # any other client (R986-700-702(2)(a)). Co-resident adults who
        # are not the client stay excluded from the hours test.
        is_client = person("ut_ccap_is_client", period.this_year)
        # weekly_hours_worked_before_lsr avoids the labor-supply feedback loop
        # that weekly_hours_worked (before_lsr + behavioral response) creates
        # in reform runs.
        hours = person("weekly_hours_worked_before_lsr", period.this_year)
        year = period.this_year
        weeks_worked = person("weeks_worked", year)
        weeks = where(weeks_worked > 0, weeks_worked, WEEKS_IN_YEAR)
        # Manual 330-2 applies the wage floor to each working parent.
        # Annual records give one combined rate. Net losses cannot offset wages.
        wages = np.round(person("employment_income", year).astype(float), 2)
        business_income = [
            np.round(person(source, year).astype(float), 2)
            for source in (
                "self_employment_income",
                "sstb_self_employment_income",
                "partnership_self_employment_net_earnings",
                "farm_operations_income",
            )
        ]
        earnings = max_(wages, 0) + max_(sum(business_income), 0)
        minimum_wage = parameters(period).gov.dol.minimum_wage
        meets_floor = (
            np.round(
                earnings.astype(float) - hours.astype(float) * weeks * minimum_wage, 2
            )
            >= 0
        )
        hours = where(meets_floor, hours, 0)
        client_count = spm_unit.sum(is_client)
        lowest_client_hours = spm_unit.min(where(is_client, hours, np.inf))
        highest_client_hours = spm_unit.max(where(is_client, hours, 0))
        # A single parent must be employed an average of at least 15 hours
        # per week (R986-700-709(2)(a)(i)); in a two-parent household, one
        # parent must average at least 30 hours per week and the other at
        # least 15 (R986-700-709(2)(b)(i)(A)).
        single_parent_eligible = highest_client_hours >= p.single_parent_min_hours
        both_parents_working_eligible = (
            highest_client_hours >= p.two_parent_second_min_hours
        ) & (lowest_client_hours >= p.two_parent_first_min_hours)
        # A two-parent household also qualifies when one parent is employed
        # and the other parent cannot provide care for the child because of
        # a physical, emotional, or mental incapacity (R986-700-709(2)(b)(i)(B)
        # and (4)(a)(iii)); is_disabled proxies the Department-verified
        # incapacity. The pathway is activity-linked: every non-disabled
        # parent must meet the single-parent hours requirement and at least
        # one parent must meet it, so a household of only non-working
        # disabled parents does not qualify.
        is_disabled = person("is_disabled", period.this_year)
        has_disabled_parent = spm_unit.any(is_client & is_disabled)
        able_parent_below_hours = (
            is_client & ~is_disabled & (hours < p.single_parent_min_hours)
        )
        incapacitated_parent_eligible = (
            has_disabled_parent
            & (spm_unit.sum(able_parent_below_hours) == 0)
            & single_parent_eligible
        )
        two_parent_eligible = (
            both_parents_working_eligible | incapacitated_parent_eligible
        )
        hours_eligible = select(
            [client_count == 1, client_count > 1],
            [single_parent_eligible, two_parent_eligible],
            default=False,
        )
        # Fall back to the CCDF activity-test input for approved activities
        # not individually modeled, such as the education and training
        # pathway (R986-700-711).
        meets_ccdf = spm_unit("meets_ccdf_activity_test", period.this_year)
        return hours_eligible | meets_ccdf
