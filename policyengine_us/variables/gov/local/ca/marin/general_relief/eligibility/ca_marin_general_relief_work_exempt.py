from policyengine_us.model_api import *


class ca_marin_general_relief_work_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from the Marin County General Relief limit on months of aid"
    definition_period = MONTH
    defined_for = "in_marin"
    reference = "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=26"

    def formula(person, period, parameters):
        p = parameters(period).gov.local.ca.marin.general_relief.eligibility
        # Section 5.1: employable people are under 65 and physically and
        # mentally able to work 25 hours or more a week.
        # Section 5.2: people with a condition that keeps them from working are
        # work-exempt, also while they wait for SSDI or SSI. The Standards name
        # no exemption for caretakers or students.
        # NOTE: the county decides from a medical form (GR61). We use an entered
        # disability, blindness, incapacity or disability benefit instead.
        aged = person("age_in_month", period) >= p.work_exempt_age
        unable_to_work = (
            add(
                person,
                period.this_year,
                [
                    "is_disabled",
                    "is_blind",
                    "is_incapable_of_self_care",
                    "meets_ssi_disability_criteria",
                    "social_security_disability",
                ],
            )
            > 0
        )
        return aged | unable_to_work
