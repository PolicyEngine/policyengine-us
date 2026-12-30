from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories._ordinary_child import (
    additional_child_groups,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)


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
    MA_COMMONHEALTH_CHILD = "MassHealth CommonHealth child"
    CHILD_DISABILITY_BUY_IN = "Medicaid buy-in for children with disabilities"
    HEALTHIER_MISSISSIPPI_WAIVER = "Healthier Mississippi Waiver"
    OPTIONAL_TARGETED_CHILD = "Optional targeted low-income child"
    FORMER_FOSTER_YOUTH = "Former foster youth"
    TRANSITIONAL = "Transitional medical assistance"
    TN_ECF_CHOICES_WORKING_DISABLED = "TennCare ECF CHOICES Working Disabled"
    CHILD_HOME_CARE = "Child Medicaid at home under institutional rules"
    LA_ACT_421_CMO = "Louisiana Act 421 Children's Medicaid Option"


class medicaid_category(Variable):
    value_type = Enum
    possible_values = MedicaidCategory
    default_value = MedicaidCategory.NONE
    entity = Person
    label = "Medicaid category"
    definition_period = YEAR

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories
        categories = p.covered

        # The adult group follows other mandatory coverage (42 CFR
        # 435.119(b)(4)) and precedes every optional group (42 U.S.C.
        # 1396a(a)(10)(A)(i)(VIII) and (ii)).
        # https://www.law.cornell.edu/uscode/text/42/1396a
        # https://www.law.cornell.edu/cfr/text/42/435.119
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
            # 5. Adult expansion, last among mandatory groups
            is_adult_for_medicaid=MedicaidCategory.ADULT,
            # 6. Optional young adult coverage
            is_young_adult_for_medicaid=MedicaidCategory.YOUNG_ADULT,
            # 42 CFR 435.232 is optional. Use the SSI spending category
            # only after mandatory groups, including expansion (435.119).
            is_pa_ssp_only_for_medicaid=MedicaidCategory.SSI_RECIPIENT,
            # Oregon Medicaid expansion CHIP follows the mandatory child,
            # pregnancy, parent and SSI groups under OAR 410-200-0410(3).
            is_or_child_for_medicaid_expansion_chip=MedicaidCategory.OPTIONAL_TARGETED_CHILD,
            # 7. Optional aged/blind/disabled pathway (non-SSI)
            is_optional_senior_or_disabled_for_medicaid=MedicaidCategory.SENIOR_OR_DISABLED,
            # Louisiana's Act 421 state-plan option provides full coverage
            # without first requiring a spenddown or a buy-in premium.
            la_act_421_cmo_eligible=MedicaidCategory.LA_ACT_421_CMO,
            medicaid_child_home_care_eligible=MedicaidCategory.CHILD_HOME_CARE,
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
        # Table 3 of the MassHealth demonstration gives otherwise
        # uncovered disabled children a separate non-worker pathway.
        variable_to_category["ma_commonhealth_child_medicaid_eligible"] = (
            MedicaidCategory.MA_COMMONHEALTH_CHILD
        )

        variable_to_category["is_child_disability_buy_in_for_medicaid"] = (
            MedicaidCategory.CHILD_DISABILITY_BUY_IN
        )

        variable_to_category["ms_hmw_eligible"] = (
            MedicaidCategory.HEALTHIER_MISSISSIPPI_WAIVER
        )
        if "is_transitional_for_medicaid" in categories:
            variable_to_category["is_transitional_for_medicaid"] = (
                MedicaidCategory.TRANSITIONAL
            )

        # TennCare III STC 20(h)(ii) makes this waiver a last resort.
        # Its members receive full state plan benefits under STC 29(b).
        variable_to_category["is_tn_ecf_choices_worker_for_medicaid"] = (
            MedicaidCategory.TN_ECF_CHOICES_WORKING_DISABLED
        )

        # Keyed by variable: two of them can lead to one category, as deemed
        # newborns and infants do.
        eligible = {
            variable: person(variable, period) for variable in variable_to_category
        }
        # SHO 21-007 Q6. The extension preserves the group under which
        # coverage was established, even if current income would change it.
        if person("medicaid_postpartum_pregnancy_services", period.first_month).any():
            original = person("medicaid_postpartum_original_group", period)
            state = person.household("state_code_str", period)
            extended = person(
                "medicaid_postpartum_pregnancy_services", period.first_month
            ) & (p.pregnant.postpartum_coverage[state] == 365)
            protected = {
                key: extended & (original == value)
                for key, value in variable_to_category.items()
            }
            # Prepend retained groups without losing normal category priority
            # for other people in this simulation.
            for key, active in protected.items():
                eligible[key] = active | (~extended & eligible[key])
        # Work requirements are normally applied after category selection.
        # Preserve optional coverage when the adult work test fails, without
        # moving adult-only applicants into another optional pathway. A state
        # looks for "any other basis for eligibility" before it denies or
        # disenrolls (42 U.S.C. 1396a(xx)(6)(A)(iii)(I)).
        adult = "is_adult_for_medicaid"
        young = "is_young_adult_for_medicaid"
        if adult in eligible and young in eligible:
            overlap = eligible[adult] & eligible[young]
            if overlap.any():
                # 42 CFR 435.603(d)(4) reserves the five percentage points
                # for eligibility under the highest applicable standard.
                # https://www.ecfr.gov/current/title-42/section-435.603
                state = person.household("state_code_str", period)
                adult_limit = p.adult.income_limit[state]
                higher_young_limit = p.young_adult.income_limit[state] > adult_limit
                within_adult_standard = medicaid_income_eligible(
                    person, period, parameters, adult_limit - 0.05
                )
                eligible[adult] = eligible[adult] & (
                    ~overlap | ~higher_young_limit | within_adult_standard
                )
                subject = overlap & person(
                    "is_medicaid_work_requirement_in_effect", period
                )
                if subject.any():
                    eligible[adult] = eligible[adult] & (
                        ~subject | person("medicaid_work_requirement_eligible", period)
                    )

        conditions = list(eligible.values())
        choices = list(variable_to_category.values())
        # 42 CFR 435.926. A verified child month can establish eligibility
        # without displacing another annual route in the remaining months.
        for child_eligible, category in additional_child_groups(
            person, period, MedicaidCategory, categories
        ):
            conditions.append(child_eligible)
            choices.append(category)
        return select(conditions, choices, default=MedicaidCategory.NONE)
