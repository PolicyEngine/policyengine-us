from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    excluded_for_long_custody,
)
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility.ne_adc_unit_member import (
    monthly_qualification,
)
from policyengine_us.variables.gov.usda.snap.eligibility._idaho_left_out_student import (
    left_out_as_student,
)
from policyengine_us.variables.gov.usda.snap.eligibility._idaho_tafi_family import (
    outside_paid_tafi_family,
)
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
    tanf_cash_this_month,
    tea_unit_is_known,
)


class is_snap_resource_excluded_person(Variable):
    value_type = bool
    entity = Person
    label = "SNAP excludes this person's resources"
    documentation = (
        "Whether the person receives SSI or public assistance (including withheld TANF), "
        "so 7 CFR 273.8(e)(17) excludes their resources, or lives in an "
        "institution excluded under 7 CFR 273.11(d). In an Arkansas family on TEA "
        "also somebody in jail for two or more full months in a row, who is no member "
        "of the household under 7 CFR 273.1(b)(7)(vi)."
    )
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-7/subtitle-B/chapter-II/subchapter-C/part-273/subpart-D/section-273.8#p-273.8(e)(17)"

    def formula(person, period, parameters):
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # TANF cash is modeled at the SPM-unit level (annual aid status or monthly
        # `receives_tanf`), so every member of a unit receiving TANF is treated
        # as a PA recipient unless the case shows otherwise. Arkansas's
        # calculated grant counts only in the months that have
        # one, and somebody outside the TEA unit receives nothing. Entered TANF
        # counts for everybody in a month without a qualifying child, because
        # nothing shows whom it covers. So does TEA in a home with two families, and
        # where two grandparents would choose the other one as the caretaker.
        spm_unit = person.spm_unit
        unit_receives_tanf = spm_unit("receives_tanf", period) | tanf_cash_this_month(
            spm_unit, period, parameters
        )
        # A calculated Idaho grant covers the TAFI family alone. The savings of a student
        # whom SNAP leaves out stay out, as on main (7 CFR 273.11(d)).
        outside = outside_paid_tafi_family(person, period, parameters)
        if outside.any():
            unit_receives_tanf = unit_receives_tanf & (
                ~outside | left_out_as_student(person, period)
            )
        # 7 CFR 273.2(j) counts grants withheld below the minimum.
        unit_receives_tanf |= spm_unit("tanf_grant_withheld", period)
        # Under 468 NAC 3-006, a withheld ADC grant covers only the
        # members who qualify for the grant, even in a larger SNAP unit.
        withheld_adc = spm_unit("ne_adc_has_unissued_grant", period)
        individually_excluded = receives_ssi
        if withheld_adc.any():
            covered = person("ne_adc_unit_member", period) & monthly_qualification(
                person, period, parameters, grant=True
            )
            individually_excluded = receives_ssi | (withheld_adc & covered)
        # Louisiana's unpaid FITAP grants and kinship care subsidies cover only
        # some of the people in a larger SNAP unit too.
        if (spm_unit.household("state_code_str", period) == "LA").any():
            individually_excluded = individually_excluded | person(
                "la_snap_cash_aid_recipient", period
            )
        # 7 CFR 273.8(e)(17) excludes only recipients' resources. Oklahoma
        # identifies nonrecipients from October 2015. SSI suffices on its own.
        if period.start >= (2015, 10, 1):
            oklahoma = person.household("state_code_str", period) == "OK"
            if oklahoma.any():
                outside_ok = (
                    oklahoma
                    & person("ok_tanf_adult_outside_case", period)
                    & ~person("ok_tanf_is_assistance_unit_member", period)
                    & ~person("is_snap_excluded_member", period)
                )
                unit_receives_tanf = unit_receives_tanf & ~outside_ok
        unit_is_known = tea_unit_is_known(spm_unit, period)
        resident = person("is_snap_institution_resident", period)
        if not unit_is_known.any():
            return individually_excluded | unit_receives_tanf | resident
        everybody = ~unit_is_known | spm_unit(
            "ar_tea_other_caretaker_would_join", period
        )
        in_tanf_unit = everybody | person("ar_tea_unit_member", period)
        # 7 CFR 273.1(b)(7)(vi): a resident of an institution is no member of the
        # household, so their resources aren't the household's. TEA leaves the same
        # person out for a stay of two full months in jail.
        p = parameters(period).gov.states.ar.dhs.tea.eligibility
        in_long_custody = excluded_for_long_custody(person, period, p)
        return (
            individually_excluded
            | (unit_receives_tanf & (in_tanf_unit | in_long_custody))
            | resident
        )
