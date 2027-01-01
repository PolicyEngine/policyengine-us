from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility.ne_adc_unit_member import (
    monthly_qualification,
)
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    excluded_for_long_custody,
)
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
    tanf_cash_this_month,
    tea_unit_is_known,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_parent_of_dependent_child import (
    grandparent_may_be_parent,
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
        # South Dakota's grant covers its assistance unit alone (ARSD 67:10:01:05),
        # so the savings of a caretaker outside it count. A unit without any
        # listed member says nothing, and a grandparent may also be a parent in it.
        south_dakota = person.household("state_code_str", period) == "SD"
        if south_dakota.any():
            member = person("sd_tanf_is_assistance_unit_member", period)
            unclear = ~spm_unit.any(member) | grandparent_may_be_parent(
                spm_unit, period
            )
            # Once another home enters ssi, Core stores 0 for a blank here. The
            # blank keeps its calculated answer.
            calculated_ssi = (
                ~reported(person, "ssi", period)
                & person("takes_up_ssi_if_eligible", period.this_year)
                & (person("ssi_if_takes_up", period) > 0)
            )
            unit_receives_tanf &= ~south_dakota | member | unclear | calculated_ssi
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
