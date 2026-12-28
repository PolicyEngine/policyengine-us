from policyengine_us.model_api import *


class MedicaidCategory(Enum):
    INFANT = "Infant"
    YOUNG_CHILD = "Young child"
    OLDER_CHILD = "Older child"
    YOUNG_ADULT = "Young adult"
    ADULT = "Adult"
    PARENT = "Parent"
    PREGNANT = "Pregnant"
    SSI_RECIPIENT = "SSI recipient"
    SENIOR_OR_DISABLED = " Senior or disabled"
    NONE = "None"
    MEDICALLY_NEEDY = "Medically needy"
    WORKING_DISABLED_BUY_IN = "Working disabled Buy-In"
    SECTION_1115_MEC_ADULT = "Section 1115 MEC adult"
    HEALTHIER_MISSISSIPPI_WAIVER = "Healthier Mississippi Waiver"
    OPTIONAL_TARGETED_CHILD = "Optional targeted low-income child"
    FORMER_FOSTER_YOUTH = "Former foster youth"
    TRANSITIONAL = "Transitional medical assistance"


class medicaid_category(Variable):
    value_type = Enum
    possible_values = MedicaidCategory
    default_value = MedicaidCategory.NONE
    entity = Person
    label = "Medicaid category"
    definition_period = YEAR

    def formula(person, period, parameters):
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories.covered

        # Federal law requires mandatory categorically needy groups to be
        # evaluated before optional groups. The ACA rules under 42 CFR 435.119
        # prohibit enrollment in the Adult expansion group if the individual
        # is eligible for a different mandatory coverage group.
        #
        # Hierarchy based on 42 CFR Part 435:
        # - Subpart B: mandatory coverage groups
        # - Section 435.119: adult expansion "not otherwise eligible" requirement
        #
        # References:
        # - https://www.law.cornell.edu/cfr/text/42/435.119
        # - https://www.law.cornell.edu/cfr/text/42/part-435/subpart-B
        variable_to_category = dict(
            # 1. SSI recipients - non-MAGI pathway
            #    Automatic Medicaid eligibility in most states (42 CFR 435.120-138)
            is_ssi_recipient_for_medicaid=MedicaidCategory.SSI_RECIPIENT,
            # 2. Children - mandatory MAGI groups (42 CFR 435.118)
            #    Deemed newborns (42 CFR 435.117) are infants with no income test.
            is_deemed_newborn_for_medicaid=MedicaidCategory.INFANT,
            is_infant_for_medicaid=MedicaidCategory.INFANT,
            is_young_child_for_medicaid=MedicaidCategory.YOUNG_CHILD,
            is_older_child_for_medicaid=MedicaidCategory.OLDER_CHILD,
            # 3. Pregnant women - mandatory MAGI (42 CFR 435.116)
            #    Evaluated before parents per state hierarchy guidance
            is_pregnant_for_medicaid=MedicaidCategory.PREGNANT,
            # 4. Parents/caretaker relatives - mandatory MAGI (42 CFR 435.110)
            is_parent_for_medicaid=MedicaidCategory.PARENT,
            # Former foster youth - mandatory, with no income test (42 CFR 435.150)
            is_former_foster_youth_for_medicaid=MedicaidCategory.FORMER_FOSTER_YOUTH,
            # 5. Young adults (19-20) - optional state coverage
            is_young_adult_for_medicaid=MedicaidCategory.YOUNG_ADULT,
            # 6. Adult expansion - mandatory but requires "not otherwise eligible"
            #    per 42 CFR 435.119, so evaluated last among mandatory groups
            is_adult_for_medicaid=MedicaidCategory.ADULT,
            # 42 CFR 435.232 is optional. Use the SSI spending category
            # only after mandatory groups, including expansion (435.119).
            is_pa_ssp_only_for_medicaid=MedicaidCategory.SSI_RECIPIENT,
            # Oregon Medicaid expansion CHIP follows the mandatory child,
            # pregnancy, parent and SSI groups under OAR 410-200-0410(3).
            is_or_child_for_medicaid_expansion_chip=MedicaidCategory.OPTIONAL_TARGETED_CHILD,
            # 7. Optional aged/blind/disabled pathway (non-SSI)
            is_optional_senior_or_disabled_for_medicaid=MedicaidCategory.SENIOR_OR_DISABLED,
            # 8. Medically needy/spenddown pathways for people otherwise
            #    outside the mandatory or optional categorical pathways.
            is_medically_needy_for_medicaid=MedicaidCategory.MEDICALLY_NEEDY,
            # 9. Medicaid Buy-In pathways for working disabled people.
            is_working_disabled_buy_in_for_medicaid=MedicaidCategory.WORKING_DISABLED_BUY_IN,
            # 10. Adult-like section 1115 demonstration coverage that
            #     provides minimum essential coverage.
            is_medicaid_1115_mec_adult=MedicaidCategory.SECTION_1115_MEC_ADULT,
        )

        # Ensure parametric reforms to the list of categories prevent those
        # categories from being selected.

        variable_to_category = {
            name: category
            for name, category in variable_to_category.items()
            if name in categories or name == "is_pa_ssp_only_for_medicaid"
        }
        variable_to_category["ms_hmw_eligible"] = (
            MedicaidCategory.HEALTHIER_MISSISSIPPI_WAIVER
        )
        if "is_transitional_for_medicaid" in categories:
            variable_to_category["is_transitional_for_medicaid"] = (
                MedicaidCategory.TRANSITIONAL
            )

        return select(
            [person(variable, period) for variable in variable_to_category.keys()],
            list(variable_to_category.values()),
            default=MedicaidCategory.NONE,
        )
