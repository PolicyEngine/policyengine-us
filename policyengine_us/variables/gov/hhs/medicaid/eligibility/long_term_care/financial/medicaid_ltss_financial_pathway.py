from policyengine_us.model_api import *


class MedicaidLTSSFinancialPathway(Enum):
    SPECIAL_INCOME = "Special income"
    INSTITUTIONAL_MEDICALLY_NEEDY = "Institutional medically needy"
    UNMODELED = "Unmodeled"


class medicaid_ltss_financial_pathway(Variable):
    value_type = Enum
    possible_values = MedicaidLTSSFinancialPathway
    default_value = MedicaidLTSSFinancialPathway.UNMODELED
    entity = Person
    label = "Medicaid LTSS financial pathway"
    definition_period = MONTH
    documentation = (
        "Identifies the modeled financial pathway for the opt-in Medicaid "
        "long-term services and supports threshold screen. Except in Ohio, "
        "modeled routes are SSI-related, so a person who is not aged, blind, "
        "or disabled is unmodeled (42 CFR 435.236; 42 CFR 435.1005); Ohio's "
        "special income level pathway covers institutional applicants "
        "regardless of age, blindness, or disability status when excess "
        "income prevents base Medicaid eligibility (Ohio Admin. Code "
        "5160:1-6-03 and 5160:1-6-03.1(B); approved Ohio SPA OH-24-0013, "
        "page 51; this screen does not test base Medicaid eligibility and "
        "routes qualifying Ohio institutional applicants directly through "
        "the special-income threshold). "
        "Institutional pathways are modeled for Texas, Delaware, Washington, "
        "New Jersey, Florida, Colorado, Ohio, Oregon, Alabama, Georgia, "
        "Indiana, and Idaho. New Jersey, Florida, Colorado, Ohio, Oregon, "
        "Alabama, Georgia, Indiana, and Idaho evaluate institutionalized "
        "applicants under individual budgets (assistance unit size 1) "
        "through the 300% special income limit (N.J.A.C. 10:71-5.6(c)5 "
        "Table B Row V; Fla. Admin. Code Ann. R. 65A-1.713(1)(d) and "
        "65A-1.716(5)(b); 10 CCR 2505-10 § 8.100.7.A and 8.100.7.C.2.a; "
        "Ohio Admin. Code 5160:1-6-03.1(B); OAR 461-155-0250(2), "
        "461-135-0745, and 461-135-0750; Ala. Admin. Code r. "
        "560-X-25-.10(1) and .11(2); GA DHS Medicaid Policy Manual §§ 2141 "
        "and 2510; 405 IAC 2-1.1-5(g) and 2-1-1(6); IDAPA 16.03.05.720). "
        "Ohio, Oregon, Alabama, and Indiana cover both "
        "nursing-facility and hospital stays of at least 30 consecutive "
        "days (Ohio Admin. Code 5160:1-6-01.1(A)(4), (20); OAR "
        "461-135-0745; Ala. Admin. Code r. 560-X-25-.11(2); 405 IAC "
        "2-1-1(6)). Georgia's modeled institutional pathway covers "
        "nursing-facility and institutionalized-hospice stays (GA DHS "
        "§§ 2141 and 2510): acute-only Hospital COA (§ 2137) is exempt "
        "from the LTSS home-equity bar under § 2316 and is unmodeled "
        "(hospital inpatient stays fail closed), and Georgia same-facility "
        "or admission-month dual-institutional couples (§§ 2502, 2503, and "
        "2510, where a $3,000 combined couple resource limit applies even "
        "across different facilities during the admission month) fail "
        "closed when flagged via "
        "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility "
        "(callers must also set that flag for Georgia admission-month "
        "dual-institutional couples in separate facilities). "
        "Idaho restricts the 300% long-term care "
        "pathway to nursing facilities and ICF/IIDs and does not start the "
        "30-day period in a hospital (IDAPA 16.03.05.720 and .735.03), so "
        "hospital inpatient stays fail closed; Idaho's PAARR disability "
        "deeming for skilled-nursing residents (§ 720.05) and 6-month "
        "same-room couple election (§ 720.01) are unmodeled (assistance "
        "unit size 2 fails closed). For New Jersey and Colorado, "
        "setting models nursing-facility residents only: acute general and "
        "Class A special hospitals excluded from New Jersey's cap under "
        "N.J.A.C. 10:71-3.14 and hospital stays outside Colorado's over-cap "
        "Income Trust route under 10 CCR 2505-10 § 8.100.7.A are unmodeled, "
        "so the institutional setting should not be used for hospitalized "
        "applicants in those states. New Jersey spouses in the same "
        "institution (N.J.A.C. 10:71-5.4(b)(2)(ii)) are also unmodeled and "
        "fail closed when flagged via "
        "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility. "
        "HCBS pathways are modeled only for Washington's "
        "source-named COPES, New Freedom, and Residential Support waivers; "
        "their enabled flags exist for reform analysis, so the disabled "
        "branch is reform-only-reachable. All other states, settings, "
        "waivers, and unsupported assistance-unit sizes are unmodeled. "
        "Aged, blind, or disabled status is an annual input, so it cannot "
        "change within a year on this monthly screen. The setting input is "
        "independent of is_in_medicaid_facility; populating only that "
        "variable leaves the setting UNKNOWN and the pathway unmodeled. "
        "Washington applies represented WAC 182-513-1340 source "
        "exclusions before comparing income with its special income "
        "limit, as required by WAC 182-513-1317(2)."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.236",
        "https://www.law.cornell.edu/cfr/text/42/435.1005",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/mepd-26-2.pdf#page=465",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=1",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1317",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1340",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-515-1505",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-5-6",
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_71%20%20MEDICAID%20ONLY.PDF#page=240",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-03.1",
        "https://www.medicaid.gov/medicaid/spa/downloads/OH-24-0013.pdf#page=51",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=313642",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-155-0250",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.10",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2141/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2510/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1.1-5",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1-1",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=47",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        setting = person("medicaid_ltss_setting", period)
        settings = setting.possible_values
        waiver = person("medicaid_ltss_waiver", period)
        waivers = waiver.possible_values
        assistance_unit_size = person("medicaid_ltss_assistance_unit_size", period)
        income = person("medicaid_ltss_individual_countable_income", period)
        special_income_limit = person("medicaid_ltss_special_income_limit", period)
        aged_blind_disabled = person("is_ssi_aged_blind_disabled", period.this_year)

        institutional = (setting == settings.INSTITUTIONAL) & (waiver == waivers.NONE)
        washington_hcbs = (setting == settings.HCBS) & (
            ((waiver == waivers.WA_COPES) & p.wa.waivers.copes.enabled)
            | ((waiver == waivers.WA_NEW_FREEDOM) & p.wa.waivers.new_freedom.enabled)
            | ((waiver == waivers.WA_RSW) & p.wa.waivers.rsw.enabled)
        )

        texas_or_delaware_institutional = (
            institutional
            & aged_blind_disabled
            & ((state == states.TX) | (state == states.DE))
            & ((assistance_unit_size == 1) | (assistance_unit_size == 2))
        )
        same_facility_unmodeled_couple = (
            ((state == states.NJ) | (state == states.GA))
            & (person.marital_unit.nb_persons() == 2)
            & person.marital_unit(
                "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility",
                period,
            )
        )
        unmodeled_hospital_inpatient = (
            (state == states.NJ) | (state == states.GA) | (state == states.ID)
        ) & person("medicaid_ltss_is_hospital_inpatient", period)
        # IDAPA 16.03.05.762: for a non-FSI married couple (no community
        # spouse) where either spouse receives SSI/AABD cash or has an
        # approved SSI/AABD application, income and resources are mutually
        # available in the separation month (unmodeled couple SSI budget);
        # fail closed for entry-month cases and model post-separation
        # continuing months individually without CP splitting.
        branch_name = getattr(person.simulation, "branch_name", "default")
        id_aabd_holder = (
            person.get_holder("id_aabd")
            if getattr(person, "simulation", None) is not None
            else None
        )
        id_aabd_input_periods = (
            id_aabd_holder.get_input_periods(branch_name=branch_name)
            if id_aabd_holder is not None
            else ()
        )
        id_aabd_has_input = (
            period in id_aabd_input_periods or period.this_year in id_aabd_input_periods
        )
        id_aabd_value = (
            person("id_aabd", period)
            if np.any(state == states.ID)
            else np.zeros_like(income)
        )
        id_aabd_explicit = (id_aabd_value > 0) if id_aabd_has_input else False
        id_unmodeled_separation_month_ssi_couple = (
            (state == states.ID)
            & ~person("medicaid_ltss_has_community_spouse", period)
            & (person.marital_unit.nb_persons() == 2)
            & person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person("id_medicaid_ltss_applying_in_separation_month", period)
            & person.marital_unit.any(
                (person("medicaid_ltss_ssi_income", period) > 0)
                | person("receives_ssi", period)
                | id_aabd_explicit
                | person(
                    "id_medicaid_ltss_receives_aabd_cash_or_approved_ssi_aabd",
                    period,
                )
            )
        )
        individual_income_cap_institutional = (
            institutional
            & (
                (
                    aged_blind_disabled
                    & (
                        (state == states.NJ)
                        | (state == states.FL)
                        | (state == states.CO)
                        | (state == states.OR)
                        | (state == states.AL)
                        | (state == states.GA)
                        | (state == states.IN)
                        | (state == states.ID)
                    )
                )
                | (state == states.OH)
            )
            & ~same_facility_unmodeled_couple
            & ~unmodeled_hospital_inpatient
            & ~id_unmodeled_separation_month_ssi_couple
            & (assistance_unit_size == 1)
        )
        washington_modeled_setting = (
            (state == states.WA)
            & aged_blind_disabled
            & (institutional | washington_hcbs)
            & (assistance_unit_size == 1)
        )
        washington_special_income = washington_modeled_setting & (
            income <= special_income_limit
        )
        washington_medically_needy = washington_modeled_setting & (
            income > special_income_limit
        )

        return select(
            [
                texas_or_delaware_institutional,
                individual_income_cap_institutional,
                washington_special_income,
                washington_medically_needy,
            ],
            [
                MedicaidLTSSFinancialPathway.SPECIAL_INCOME,
                MedicaidLTSSFinancialPathway.SPECIAL_INCOME,
                MedicaidLTSSFinancialPathway.SPECIAL_INCOME,
                MedicaidLTSSFinancialPathway.INSTITUTIONAL_MEDICALLY_NEEDY,
            ],
            default=MedicaidLTSSFinancialPathway.UNMODELED,
        )
