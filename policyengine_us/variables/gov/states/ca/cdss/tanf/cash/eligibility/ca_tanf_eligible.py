from policyengine_us.model_api import *


class ca_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the California CalWORKs"
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=3",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=25",
    )

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        financial_eligible = spm_unit("ca_tanf_financial_eligible", period)
        resources_eligible = spm_unit("ca_tanf_resources_eligible", period)
        # At least one person must remain in the AU after SSI/SSP recipients
        # are excluded (MPP 82-832.1(d)).
        has_au_member = spm_unit("ca_tanf_assistance_unit_size", period) > 0

        eligible = (
            demographic_eligible
            & financial_eligible
            & resources_eligible
            & has_au_member
        )
        # MPP 82-804.1 requires a caretaker relative in the home from July 1,
        # 1998. Apply the rule starting with the first full calendar year.
        if period.start.year < 1999:
            return eligible

        person = spm_unit.members
        # The federal age limits are first recorded on July 1, 2010.
        age_period = "2010-07-01" if period.start < (2010, 7, 1) else period
        p = parameters(age_period).gov.hhs.tanf.cash.eligibility.age_limit
        in_school = person("is_in_secondary_school", period)
        child = person("age", period) < where(in_school, p.student, p.non_student)
        alone = spm_unit.household("household_size", period) == 1
        # MPP 82-836.1 allows a pregnant person to qualify alone at any age.
        pregnant = spm_unit.any(person("is_pregnant", period))
        child_alone = alone & spm_unit.any(child) & ~pregnant
        return eligible & ~child_alone
