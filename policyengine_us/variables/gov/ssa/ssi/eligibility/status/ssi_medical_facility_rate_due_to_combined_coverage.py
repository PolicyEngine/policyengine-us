from policyengine_us.model_api import *


class ssi_medical_facility_rate_due_to_combined_coverage(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "SSI medical facility rate depends on combined insurance coverage"
    documentation = (
        "Private insurance is decisive for the federal rate. A state "
        "supplement that treats residents of Medicaid-majority facilities "
        "differently reads ssi_state_supplement_living_arrangement, which "
        "leaves these children out."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.414",
        "https://www.law.cornell.edu/uscode/text/42/1382c#c",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500520011#c6",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500520011#e3",
        "https://www.law.cornell.edu/cfr/text/20/416.212#b",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500520140#e",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ssa.ssi.eligibility.child
        if not p.medical_facility_combined_coverage_applies:
            return False

        # In the month of the 18th birthday the under-18 rule still applies
        # (SI 00520.011 E.3), so enter monthly_age as 17 for that month.
        return (
            (
                person("age_in_month", period)
                < p.medical_facility_combined_coverage_age_limit
            )
            & ~person("is_ssi_married", period.this_year)
            & ~person("is_household_head", period.this_year)
            & person("ssi_lives_in_medical_treatment_facility", period)
            & ~person("ssi_temporary_institutionalization_applies", period)
            & ~person("ssi_medicaid_pays_majority_of_care", period)
            & person("ssi_medicaid_and_private_insurance_pay_majority_of_care", period)
        )
