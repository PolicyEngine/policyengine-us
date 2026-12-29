from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.states.mn.dhs.msa.mn_msa_living_arrangement import (
    MNMSALivingArrangement,
    effective_arrangement,
)


class mn_msa_payment_category(Variable):
    value_type = Enum
    entity = Person
    label = "Minnesota Supplemental Aid payment category"
    definition_period = MONTH
    defined_for = StateCode.MN
    possible_values = MNMSALivingArrangement
    default_value = MNMSALivingArrangement.INDIVIDUAL_LIVING_ALONE
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.2",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-073585.pdf#page=4",
    )

    def formula(person, period, parameters):
        # Recipients in Medicaid-financed institutional care are paid under
        # the FLA-D personal-needs cap regardless of reported arrangement.
        # Minn. Stat. 256D.44 subd. 2 gives the living-alone standard to a
        # person eligible for the housing allowance, eligible for a medical
        # assistance home and community-based services waiver, or with the
        # local agency's placement determination under 256I.04 subd. 1a.
        # Neither of the last two requires living in a Housing Support
        # setting.
        federal_arrangement = person("ssi_state_supplement_living_arrangement", period)
        federal_values = federal_arrangement.possible_values
        in_medicaid_facility = person("is_in_medicaid_facility", period.this_year) | (
            federal_arrangement == federal_values.MEDICAL_TREATMENT_FACILITY
        )
        living_arrangement = effective_arrangement(person, period)
        LA = MNMSALivingArrangement
        living_alone_pathway = (
            person("mn_msa_housing_assistance_eligible", period)
            | person("mn_msa_hcbs_waiver_eligible", period)
            | person("mn_msa_housing_support_plan_approved", period)
        )
        is_couple = LA.is_couple(living_arrangement)
        apply_housing_standard = where(
            is_couple,
            (
                _ssi_couple_total(
                    person, period.this_year, living_alone_pathway.astype(int)
                )
                > 0
            ),
            living_alone_pathway,
        )
        pre_1994_alone = living_arrangement == LA.COUPLE_LIVING_ALONE_PRE_1994
        pre_1994_with_others = (
            living_arrangement == LA.COUPLE_LIVING_WITH_OTHERS_PRE_1994
        )
        amount = parameters(period).gov.states.mn.dhs.msa.assistance_standard.amount
        has_pre_1994_alone_amount = hasattr(
            amount, LA.COUPLE_LIVING_ALONE_PRE_1994.name
        )
        has_pre_1994_with_others_amount = hasattr(
            amount, LA.COUPLE_LIVING_WITH_OTHERS_PRE_1994.name
        )

        # Subdivision 2 specifies the ordinary living-alone standards.
        # Use the ordinary category before a pre-1994 amount is available.
        return select(
            [
                in_medicaid_facility,
                apply_housing_standard
                & (living_arrangement == LA.INDIVIDUAL_LIVING_WITH_OTHERS),
                (apply_housing_standard & is_couple)
                | (pre_1994_alone & (not has_pre_1994_alone_amount)),
                pre_1994_with_others & (not has_pre_1994_with_others_amount),
                # Paid as living alone, on the amounts of unsettled_amounts.
                living_arrangement == LA.UNSETTLED,
            ],
            [
                LA.MEDICAID_FACILITY.index,
                LA.INDIVIDUAL_LIVING_ALONE.index,
                LA.COUPLE_LIVING_ALONE.index,
                LA.COUPLE_LIVING_WITH_OTHERS.index,
                LA.INDIVIDUAL_LIVING_ALONE.index,
            ],
            default=living_arrangement,
        )
