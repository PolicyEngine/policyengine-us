from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility.ne_adc_unit_member import (
    monthly_qualification,
    months_covered_by_grant,
)


# First full cooling season under 476 NAC 2 effective June 26, 2022.
FIRST_FULL_SEASON = 2023


class ne_liheap_cooling_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Nebraska LIHEAP regular cooling assistance eligibility"
    defined_for = StateCode.NE
    reference = (
        # PDF pages 1-3
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/476%20NAC%202%20(06-26-2022).pdf/1747#page=1",
        # 476 NAC 3-002.02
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
        # 2-003(A) requires a child under 6 who receives ADC. Annual TANF
        # records payment to the unit. Check child coverage month by month.
        paid = spm_unit("tanf", period)
        receives_adc = paid > 0
        # Use monthly grants only when they account for the paid total.
        # An independently reported annual amount does not date the grant.
        dated = paid == add(spm_unit, period, ["ne_adc"])
        is_young_child = included & (age < p.adc_child_age_limit)
        months = period.get_subperiods(MONTH)
        current_rule = period.start.year >= FIRST_FULL_SEASON
        # Before 2023, unit membership includes children still serving the
        # five-year wait.
        members = (
            months_covered_by_grant(person, period, parameters)
            if current_rule
            else [person("ne_adc_unit_member", month) for month in months]
        )
        covers_child = []
        for month, member in zip(months, members):
            # An answer on who is paid settles it for that person.
            recipient = person("ne_adc_paid_recipient", month)
            paid_month = ~dated | (spm_unit("ne_adc", month) > 0)
            covered = where(
                recipient >= 0,
                recipient == 1,
                member & spm_unit.project(paid_month),
            )
            covers_child.append(spm_unit.any(is_young_child & covered))
        # A grant withheld under $10 counts as receipt (45 CFR
        # 233.20(a)(3)(viii)(D)) only for children the grant covers. A blank
        # answer beside somebody else's entry counts as a no here.
        withheld_for_child = np.logical_or.reduce(
            [
                spm_unit("ne_adc_has_unissued_grant", month)
                & spm_unit.any(
                    is_young_child
                    & person("ne_adc_unit_member", month)
                    & monthly_qualification(person, month, parameters, grant=True)
                )
                for month in months
            ]
        )
        # One month of coverage suffices for an annual paid grant.
        paid_for_child = receives_adc & np.logical_or.reduce(covers_child)
        adc_child = paid_for_child | withheld_for_child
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
        # 476 NAC 2-003(D)
        air_conditioner = current_rule & spm_unit.any(
            included & person("ne_liheap_air_conditioner_within_four_years", period)
        )
        # FY2026 plan section 3.3 requires subsidized households and renters
        # with utilities in rent to be "responsible for a portion of the
        # cooling utilities", the sentence section 2.3 sets for heating. It is
        # read as ne_liheap_eligible reads section 2.3: an unsubsidized renter
        # with utilities in the rent is responsible, since 476 NAC 3-002.02
        # lets the Department pay a household directly "if utilities are
        # included in rent" for every 3-001 payment type, cooling included. A
        # household receiving housing assistance or living in public housing
        # needs a cooling cost of its own.
        subsidized = spm_unit("receives_housing_assistance", period) | (
            spm_unit.household("is_in_public_housing", period)
        )
        utilities_in_rent = ~spm_unit.household("tenant_pays_utilities", period) & (
            add(spm_unit, period, ["rent"]) > 0
        )
        # A cooling cost apart from rent (has_cooling_expense) is a PolicyEngine
        # convention of the all-state cooling work. 476 NAC 2-003 does not
        # specify a separate cooling cost.
        responsible = spm_unit("has_cooling_expense", period) | (
            utilities_in_rent & ~subsidized
        )
        # The cooling table has no fuel column, so heating_type is not read.
        return (
            spm_unit("ne_liheap_income_eligible", period)
            & responsible
            & (adc_child | elderly_member | medical_member | air_conditioner)
        )
