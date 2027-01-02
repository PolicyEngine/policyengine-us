from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class ne_child_care_subsidy_authorization_continues(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska Child Care Subsidy authorization continues for this child"
    definition_period = MONTH
    documentation = (
        "Enter the child's monthly authorization status for the age-13 extension. "
        "The review is the family's periodic renewal. Enter monthly_age for "
        "the review month or a later month in that year before the child "
        "turns 13. A yearly age of 13 alone cannot date the birthday."
    )
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=9",
        "https://dhhs.ne.gov/Child%20Care%20Documents/ACF-118%20CCDF%20FFY%202025-2027%20For%20Nebraska%20-%20APPROVED.pdf#page=16",
    )
    defined_for = StateCode.NE

    def formula(person, period, parameters):
        # 392 NAC 2-004(E) extends coverage only through the current period.
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy.age_threshold
        age = person("age_in_month", period)
        special_needs = person("ne_dhhs_has_special_needs", period.this_year)
        within_limit = (age < p.base + 1) | (
            special_needs & (age < p.special_needs + 1)
        )
        family_child = person("ne_child_care_subsidy_family_eligible_child", period)
        # After the review month, continued enrollment implies the extension
        # is still needed if no child qualifies under the ordinary age limits.
        can_enroll_without_extension = person.spm_unit.any(family_child & within_limit)
        # An extension can cross New Year. Look back through the prior
        # year as a child can be 13 in parts of two calendar years.
        months = (
            period.last_year.get_subperiods(MONTH)
            + period.this_year.get_subperiods(MONTH)[: period.start.month]
        )
        closed = np.zeros_like(within_limit)
        for month in months:
            reviewed = person.spm_unit(
                "ne_child_care_subsidy_at_redetermination", month
            )
            if month.this_year != period.this_year:
                # A review alone does not establish prior enrollment.
                reviewed = reviewed & person.spm_unit(
                    "ne_child_care_subsidy_enrolled", month
                )
            if not np.any(reviewed):
                continue
            review_age = person("age_in_month", month)
            age_entered = person("medicaid_ltss_monthly_age_explicit_marker", month)
            # First full month under 392 NAC 2-004(E). A later reported
            # age below 13 rules out this cutoff, never a prior closure.
            if month.start >= (2020, 10, 1):
                # The marker itself can carry forward when nobody supplies
                # a monthly age. Require an input in the exact month too.
                explicit = age_entered & has_input_for_period(
                    person.simulation, "monthly_age", month
                )
                uncertain = reviewed & ~explicit & (review_age >= p.base + 1)
                for later in month.this_year.get_subperiods(MONTH)[month.start.month :]:
                    if not np.any(uncertain):
                        break
                    if not has_input_for_period(
                        person.simulation, "monthly_age", later
                    ):
                        continue
                    reported = person(
                        "medicaid_ltss_monthly_age_explicit_marker", later
                    )
                    younger = reported & (person("age_in_month", later) < p.base + 1)
                    reviewed = reviewed & ~(uncertain & younger)
                    uncertain = uncertain & ~younger
            if month != period:
                # A reported birthday settles even a lone child's cutoff.
                reviewed = reviewed & (can_enroll_without_extension | age_entered)
            closed |= (
                reviewed & (review_age >= p.base + 1) & (review_age < p.enrolled + 1)
            )
        enrolled = person.spm_unit("ne_child_care_subsidy_enrolled", period)
        return enrolled & ~closed
