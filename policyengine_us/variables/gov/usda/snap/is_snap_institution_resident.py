from policyengine_us.model_api import *


class is_snap_institution_resident(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Resident of an institution excluded from SNAP"
    documentation = (
        "For each month, ssi_lives_in_medical_treatment_facility, "
        "is_in_medicaid_facility or medicaid_ltss_setting of INSTITUTIONAL "
        "means living there and receiving most meals there. Do not enter "
        "these for a hospital stay of a few days. A month covered by "
        "ssi_temporary_institutionalization_applies stays with the household. "
        "For two or more consecutive full months in jail, the model treats "
        "each of those months as institutional residence. "
        "7 CFR 273.1(b)(7)(vi) sets no duration cutoff. "
        "The treatment center exception covers a participant and children "
        "living there. Enter money sent home as income of the recipient, "
        "for example as financial_assistance. For a spouse at home see "
        "is_snap_resident_supporting_spouse."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/7/273.1#b_7_vi",
        "https://www.law.cornell.edu/cfr/text/7/273.11#d",
    )

    def formula(person, period, parameters):
        setting = person("medicaid_ltss_setting", period)
        in_facility = (
            person("ssi_lives_in_medical_treatment_facility", period)
            | person("is_in_medicaid_facility", period)
            | (setting == setting.possible_values.INSTITUTIONAL)
        )
        # The rule does not specify when a short stay becomes residence.
        short_stay = person("ssi_temporary_institutionalization_applies", period)
        treated = in_facility & person("is_in_substance_use_treatment_program", period)
        # 273.1(b)(7)(vi)(B) also covers children living at the center.
        child_of_treated = person("is_child", period.this_year) & person.spm_unit.any(
            treated
        )

        def in_jail_all_month(month):
            return person("is_incarcerated", month) & person(
                "ssi_in_public_institution_full_month", month
            )

        jailed = in_jail_all_month(period)
        if jailed.any():
            jailed = jailed & (
                in_jail_all_month(period.last_month)
                | in_jail_all_month(period.offset(1))
            )
        return jailed | (in_facility & ~short_stay & ~treated & ~child_of_treated)
