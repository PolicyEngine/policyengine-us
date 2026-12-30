from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga._case import case_grant


class ca_ala_general_assistance_payable_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible Alameda County General Assistance applicant with aid remaining"
    definition_period = MONTH
    defined_for = "ca_ala_general_assistance_eligible_person"
    reference = "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=16"

    def formula(person, period, parameters):
        p = parameters(period).gov.local.ca.ala.general_assistance
        if not p.january_2019_rules_apply:
            return np.ones(person.count, dtype=bool)
        used = person("ca_ala_general_assistance_earlier_months_of_aid", period)
        # 9-2-4.21. Count positive full-month grants in chronological order.
        # A unit override of zero records a month before application.
        for month in period.this_year.get_subperiods(MONTH)[: period.start.month - 1]:
            if not parameters(
                month
            ).gov.local.ca.ala.general_assistance.january_2019_rules_apply:
                continue
            payable = person("ca_ala_general_assistance_payable_person", month)
            exempt = person("ca_ala_general_assistance_exempt_from_time_limit", month)
            paid = person.spm_unit("ca_ala_general_assistance", month) > 0
            used = used + (
                payable & ~exempt & paid & (case_grant(person, month, parameters) > 0)
            )
        exempt = person("ca_ala_general_assistance_exempt_from_time_limit", period)
        return exempt | (used < p.time_limit.months)
