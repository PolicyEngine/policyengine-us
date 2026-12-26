from policyengine_us.model_api import *


class ne_liheap_cooling_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Nebraska LIHEAP regular cooling assistance eligibility"
    defined_for = StateCode.NE
    reference = (
        # PDF pages 1-3
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/476%20NAC%202%20(06-26-2022).pdf/1747#page=1",
        # 476 NAC 3-002.01 and 3-002.02
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/476%20NAC%203%20(12-26-2020).pdf/1748#page=1",
        # PDF pages 9,11-12
        "https://liheapch.acf.gov/docs/2026/state-plans/NE_Plan_2026.pdf#page=9",
        "https://dhhs.ne.gov/Documents/Low%20Income%20Home%20Energy%20Assistance%20Program%20%28LIHEAP%29%20Guidance%20Document%202026.pdf#page=4",
        # FY2027 plan section 3.3, PDF pages 11-12
        "https://liheapch.acf.gov/docs/2027/state-plans/NE_Plan_2027.pdf#page=11",
        # FY2027 Guidance Document, 476 NAC Supplemental Information, Cooling
        # Assistance (Form IM-55)
        "https://dhhs.ne.gov/Guidance%20Docs/Low%20Income%20Home%20Energy%20Assistance%20Program%20%28LIHEAP%29%20Guidance%20Document.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.liheap.cooling
        person = spm_unit.members
        age = person("age", period)
        # 476 NAC 2-002.02 excludes members who fail the citizenship and
        # residency rules, so they cannot be the qualifying member.
        included = person("is_snap_immigration_status_eligible", period.first_month)
        # 2-003(A) requires a child under 6 who receives ADC. ADC receipt is
        # known only for the whole unit, so a child under 6 in a unit that
        # receives ADC qualifies even if that child is outside the grant.
        receives_adc = spm_unit("tanf", period) > 0
        # 476 NAC 2-003(A) and (B). Disability is not one of the 2-003 routes.
        young_child = spm_unit.any(included & (age < p.adc_child_age_limit))
        adc_child = young_child & receives_adc
        elderly_member = spm_unit.any(included & (age >= p.elderly_age))
        # 476 NAC 2-003(C): a member with "a severe illness or condition which
        # is aggravated by extreme heat as verified by a medical statement
        # signed by a licensed healthcare provider". The FY2027 Guidance
        # Document (page 5) takes the statement on Form IM-55, and FY2027 plan
        # section 3.3 lists medical necessity. has_medical_need_for_cooling
        # carries the provider-verified condition.
        medical_member = spm_unit.any(
            included & person("has_medical_need_for_cooling", period)
        )
        # 476 NAC 2-003(D): a member who "has received an air conditioner from
        # the Department within four years of the application date".
        air_conditioner_member = spm_unit.any(
            included & person("ne_liheap_received_dhhs_air_conditioner", period)
        )
        # FY2026 plan section 3.3 requires subsidized households and renters
        # with utilities in rent to be "responsible for a portion of the
        # cooling utilities", the sentence section 2.3 sets for heating. It is
        # read as ne_liheap_eligible reads section 2.3: an unsubsidized renter
        # with utilities in the rent is responsible, since 476 NAC 3-002.02
        # lets the Department pay a household directly "if utilities are
        # included in rent" for every 3-001 payment type, cooling included. A
        # household receiving housing assistance or living in public housing
        # needs an electric bill or cooling cost of its own.
        subsidized = spm_unit("receives_housing_assistance", period) | (
            spm_unit.household("is_in_public_housing", period)
        )
        utilities_in_rent = ~spm_unit.household("tenant_pays_utilities", period) & (
            add(spm_unit, period, ["rent"]) > 0
        )
        # 476 NAC 2-003(D) names a DHHS air conditioner as one route to
        # eligibility. No separate cooling cost is required. Section 3-002.01
        # asks only for the provider's name and the household's account number.
        # A household with an electric bill of its own is therefore responsible
        # without has_cooling_expense, which still works on its own for a
        # household that does not enter the bill.
        has_electric_bill = spm_unit("pre_subsidy_electricity_expense", period) > 0
        responsible = (
            has_electric_bill
            | spm_unit("has_cooling_expense", period)
            | (utilities_in_rent & ~subsidized)
        )
        # The cooling table has no fuel column, so heating_type is not read.
        return (
            spm_unit("ne_liheap_income_eligible", period)
            & responsible
            & (adc_child | elderly_member | medical_member | air_conditioner_member)
        )
