from policyengine_us.model_api import *


class ny_heap_categorically_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "New York HEAP categorical income eligibility"
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-393.4",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-398-4.5",
        "https://liheapch.acf.gov/docs/2026/state-plans/NY_Plan_2026.pdf#page=5",
        # PDF pages 37, 110.
        "https://otda.ny.gov/programs/heap/HEAP-manual.pdf#page=37",
    )
    documentation = (
        "Receipt of SNAP, TANF or Code A SSI. 18 NYCRR 393.4(b), (c)(1)(iii) and the "
        "manual glossary define Code A as an SSI individual or couple living alone "
        "in the federal own-household arrangement, so the SPM unit may hold no one "
        "but the recipient or the recipient couple, foster members aside, unless "
        "a recipient counts as living alone under 18 NYCRR 398-4.5(a)(1). Two "
        "recipients count as a couple if they share a return or a marital unit, if "
        "both returns are separate, or if is_married, spm_unit_is_married, "
        "cohabitating_spouses or a joint SSI claim shows the marriage. A member in "
        "a care setting, such as family care, doesn't end living alone. "
        "Set ny_ssp_living_arrangement to LIVING_ALONE for a recipient who "
        "prepares most meals separately or has them prepared separately. Recurring "
        "receipt on the application date is approximated; expedited/emergency-only "
        "benefits and roomer-only awards cannot be distinguished. Chapter 8 D.10 "
        "also qualifies Safety Net Assistance, but no NY-specific receipt input "
        "identifies it."
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        arrangement = person("ssi_federal_living_arrangement", period.first_month)
        own_household = arrangement == arrangement.possible_values.OWN_HOUSEHOLD
        # The manual (page 37) asks about SSI at application. January, inside the
        # winter season, stands in for that month, as for the living arrangement.
        # Annual receipt of SNAP or TANF stands in for January.
        receives_ssi = (person("ssi", period.first_month) > 0) | person(
            "receives_ssi", period.first_month
        )
        excluded = person("ny_heap_is_excluded_person", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        january = period.first_month
        included = ~excluded
        people = spm_unit.sum(included)
        # A member in a care setting doesn't end living alone. Read the setting
        # here because another family's ny_ssp_living_arrangement entry stops
        # Core from working out this family's.
        care = person("ny_ssp_care_setting", january)
        in_facility = person("ssi_lives_in_medical_treatment_facility", january)
        at_home = included & (care == care.possible_values.NONE) & ~in_facility
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        marital_unit = person.marital_unit.reference_entity.members_entity_id

        def in_one(unit):
            low = spm_unit.min(where(included, unit, np.inf))
            return low == spm_unit.max(where(included, unit, -1))

        # Two recipients are a couple if they share a return or a marital unit, if
        # both file separate returns or if one of them reports the marriage. A
        # spouse on a return makes is_married and spm_unit_is_married true, so
        # those two count as a report only where no return has one.
        role = person("is_tax_unit_spouse", period)
        family_married = person.family("is_married", period) & ~person.family.any(role)
        unit_married = spm_unit("spm_unit_is_married", period) & ~spm_unit.any(role)
        reports_spouse = (
            family_married
            | person.tax_unit("cohabitating_spouses", period)
            | person("ssi_claim_is_joint", period)
            | person("ssi_couple_computation_applies", january)
        )
        status = person.tax_unit("filing_status", period)
        separate = status == status.possible_values.SEPARATE
        files_apart = separate & ~person("is_separated", period)
        couple = (people == 2) & (
            in_one(tax_unit)
            | in_one(marital_unit)
            | (spm_unit.sum(included & files_apart) == 2)
            | unit_married
            | spm_unit.any(included & reports_spouse)
        )
        # 18 NYCRR 398-4.5(a)(1): somebody who lives with others but, for
        # example, prepares meals separately counts as living alone.
        state = person("ny_ssp_living_arrangement", january)
        state_alone = included & (state == state.possible_values.LIVING_ALONE)
        living_alone = spm_unit.all(excluded | (receives_ssi & head_or_spouse)) & (
            (people <= 1)
            | (spm_unit.sum(at_home) == 1)
            | couple
            | spm_unit.any(state_alone)
        )
        qualifying_ssi = living_alone & spm_unit.any(
            receives_ssi
            & own_household
            & person("is_citizen_or_legal_immigrant", period)
            & ~excluded
        )
        return (add(spm_unit, period, ["snap", "tanf"]) > 0) | qualifying_ssi
