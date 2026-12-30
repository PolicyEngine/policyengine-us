from policyengine_us.model_api import *


class ar_tea_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Arkansas TEA citizenship or immigration status requirement"
    documentation = (
        "A citizen, or a qualified noncitizen who has held that status for five "
        "years or is exempt from the wait. The exemptions are the ones that the "
        "model's federal Medicaid test uses: refugees and similar statuses, and "
        "people with a military connection. Residents under a Compact of Free "
        "Association and trafficking victims don't wait either (8 U.S.C. "
        "1613(b)(3); 22 U.S.C. 7105(b)(1)). "
        "Arkansas also names permanent residents with 40 qualifying quarters, "
        "but 8 U.S.C. 1613 does not exempt them, so they wait. "
        "years_since_us_entry counts the years, and the wait is over when it "
        "isn't entered. A status that becomes a qualified one during a month "
        "counts from that month: Compact of Free Association residents do from "
        "March 2024 (Pub. L. 118-42, division G, section 209(f))."
    )
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = (
        # 20 CAR § 502-407(a)(4).
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=67",
        "https://uscode.house.gov/us/usc/t8/s1613/",
        "https://uscode.house.gov/us/usc/t22/s7105/",
        "https://www.govinfo.gov/content/pkg/PLAW-118publ42/html/PLAW-118publ42.htm",
    )

    def formula(person, period, parameters):
        year = period.this_year
        wait_years = parameters(period).gov.hhs.tanf.five_year_bar_years
        p = parameters(period).gov.hhs.medicaid.eligibility
        status = person("immigration_status", year)
        statuses = status.possible_values
        citizen = status == statuses.CITIZEN
        if has_input_for_period(
            person.simulation, "is_citizen_or_legal_immigrant", year
        ):
            qualified = person("is_citizen_or_legal_immigrant", year)
        else:
            # The yearly variable reads January's list, so read the list at the
            # end of the month here.
            qualified_statuses = parameters(
                period.stop
            ).gov.dhs.immigration.qualified_noncitizen_status
            qualified = citizen | np.isin(status.decode_to_str(), qualified_statuses)
        if period.start.year >= 2002:
            military = person("is_snap_alien_military_connected", year)
        else:
            # The regulation behind that variable started on January 20, 2001. The
            # statute names the same people and sets no ages for a dependent child.
            served = person("is_veteran", year) | person("is_military", year)
            filer_served = person.tax_unit.any(
                served & person("is_tax_unit_head_or_spouse", year)
            )
            military = person.marital_unit.any(served) | (
                person("is_tax_unit_dependent", year) & filer_served
            )
        no_wait = (
            np.isin(status.decode_to_str(), p.bar_exempt_immigration_statuses)
            | (status == statuses.COFA_RESIDENT)
            | (status == statuses.T_STATUS_OR_PRIMA_FACIE_APPLICATION)
            | military
            | (person("years_since_us_entry", year) >= wait_years)
        )
        return qualified & (citizen | no_wait)
