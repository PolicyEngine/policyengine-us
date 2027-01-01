from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.selected_marketplace_plan_category import (
    MarketplacePlanCategory,
)


def ruled_out_by_plan(person, period, parameters):
    """Whether a bronze plan bars a member with, and one without, federal subsidies."""
    p = parameters(period).gov.states.wa.wahbe.cascade_care_savings
    bronze = (
        person.tax_unit("selected_marketplace_plan_category", period)
        == MarketplacePlanCategory.BRONZE
    )
    # An American Indian or Alaska Native can choose any exchange plan.
    tribal = person("is_american_indian_or_alaska_native_for_chip", period) | person(
        "is_american_indian_or_alaska_native_for_medicaid_ce", period
    )
    barred = bronze & ~tribal
    return barred, barred & ~p.bronze_plan_qualifies


class wa_cascade_care_savings_member_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Member eligible for Washington Cascade Care Savings"
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/rcw/default.aspx?cite=43.71.110",
        "https://www.wahbexchange.org/content/dam/wahbe-assets/materials/collateral/cc/FinalPY2026CascadeCareSavingsPolicy_Combined.pdf#page=11",
        "https://www.wahbexchange.org/content/dam/materials/communications/legislative/2025/WAHBE_Final_PY_2026_Cascade_Care_Savings_Maximum_Per_Member_Per_Month_Methodology.pdf#page=5",
    )
    documentation = (
        "A person is a Cascade Care Savings enrollee if they fall in Group 1, "
        "2 or 3. Group 1 members are eligible for the federal ACA premium "
        "tax credit (embedding on-Marketplace enrollment, the MFS exclusion, "
        "immigration/TIN status, and the required-contribution income test). "
        "Group 2 members are QHP-eligible but not eligible for the federal "
        "credit; the model identifies those outside the federal tax family "
        "(someone another taxpayer can claim, or a dependent of a return with "
        "such a filer), since Policy Section 4(2) does not exclude them. "
        "Group 3 members are undocumented residents and asylum applicants "
        "without lawful presence who lack minimum essential "
        "coverage through a state medical assistance program: they are excluded "
        "if eligible for Washington Apple Health Expansion (undocumented adults) "
        "or Apple Health for Kids (children under 19), per Policy Section "
        "4(1)(f), which also avoids double counting with the Medicaid-cost "
        "proxy in healthcare_benefit_value. Group 3 further requires the member "
        "not be premium-tax-credit-eligible, making Groups 1 and 3 mutually "
        "exclusive. From 2027 Group 2 also includes visa holders and qualifying "
        "asylum applicants, including those with work permits, barred from "
        "the federal credit by status. Refugees, asylees and others losing "
        "the credit still receive $0 through this route (issue 9553). "
        "Bronze excludes members except eligible American Indians and Alaska "
        "Natives and, from 2027, members without federal subsidies."
    )

    def formula(person, period, parameters):
        group_1 = person("is_aca_ptc_eligible", period)
        immigration_status = person("immigration_status", period)
        undocumented = (
            immigration_status == immigration_status.possible_values.UNDOCUMENTED
        ) | person("is_asylum_applicant_without_lawful_presence", period)
        # Group 3 excludes members with minimum essential coverage through a
        # state medical assistance program (Policy Section 4(1)(f)): Apple
        # Health Expansion covers undocumented adults and Apple Health for Kids
        # covers children under 19 regardless of immigration status. Excluding
        # both avoids double counting with the Medicaid-cost proxy. Requiring
        # ~group_1 makes Groups 1 and 3 structurally mutually exclusive.
        apple_health_expansion = person("wa_apple_health_expansion_eligible", period)
        apple_health_kids = person("wa_apple_health_kids_eligible", period)
        # Policy Section 4(1)(b): an eligible enrollee "is QHP eligible". 42
        # U.S.C. 18032(f)(1)(B) bars an incarcerated person, other than one
        # held pending the disposition of charges.
        incarcerated = person("is_incarcerated_all_year", period)
        group_3 = (
            undocumented
            & ~apple_health_expansion
            & ~apple_health_kids
            & ~group_1
            & ~incarcerated
        )
        # Group 2: QHP-eligible enrollees outside the federal tax family. The
        # PMPM methodology defines Group 2 as QHP-eligible residents "not
        # eligible for APTC Federal subsidies but eligible for CCS", and
        # Policy Section 4(2) does not list being claimable among its
        # exclusions. Enrollment includes covered children who add no marginal
        # premium, and excludes those barred by immigration status, so Groups
        # 2 and 3 do not overlap. Count enrollees before the cap under
        # Policy Section 5(1)(c)-(d).
        outside_tax_family = person("is_aca_marketplace_enrollee", period) & ~person(
            "is_aca_tax_family_member", period
        )
        barred_by_status = person(
            "wa_cascade_care_savings_credit_barred_by_status", period
        )
        group_2 = outside_tax_family | (barred_by_status & ~group_1)
        with_federal, without_federal = ruled_out_by_plan(person, period, parameters)
        return (group_1 & ~with_federal) | ((group_2 | group_3) & ~without_federal)
