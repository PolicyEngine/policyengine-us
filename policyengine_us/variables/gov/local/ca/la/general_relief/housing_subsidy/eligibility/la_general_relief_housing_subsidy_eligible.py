from policyengine_us.model_api import *


class la_general_relief_housing_subsidy_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Los Angeles County General Relief Housing Subsidy"
    definition_period = YEAR
    # Person has to be a resident of LA County
    defined_for = "la_general_relief_eligible"
    reference = (
        "https://dpss.lacounty.gov/en/cash/gr/housing.html",
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/gr/homelessness/housing-subsidy-management-program.html",
    )

    def formula(spm_unit, period, parameters):
        household = spm_unit.household
        # Person has to experience homelessness
        # Considering people who are about to loose housing as homeless
        homeless = household("is_homeless", period)
        # Person has to be aprt of other specific programs to be eligible for the housing subsidy
        program_eligible = spm_unit(
            "la_general_relief_housing_subsidy_program_eligible", period
        )
        # Person or couple can not have dependents
        dependents = add(spm_unit, period, ["tax_unit_dependents"])
        # General relief cannot be under the rent subsidy amounts
        gr_amount_eligible = spm_unit(
            "la_general_relief_housing_subsidy_base_amount_eligible", period
        )
        eligible = program_eligible & homeless & (dependents == 0) & gr_amount_eligible
        # 2022 is the first full year of the July 2021 schedule.
        if period.start.year < 2022:
            return eligible

        # DPSS 46-103. Use December's case size as for the base grant above.
        december = period.get_subperiods(MONTH)[-1]
        couple = spm_unit("la_general_relief_spouse_case", december)
        p = parameters(period).gov.local.ca.la.general_relief.housing_subsidy.max_rent
        limit = where(couple, p.married, p.single) * MONTHS_IN_YEAR
        # With other residents, the rent may include their shares.
        case_only = spm_unit.nb_persons() == where(couple, 2, 1)
        over_limit = case_only & (add(spm_unit, period, ["rent"]) > limit)
        return eligible & ~over_limit
