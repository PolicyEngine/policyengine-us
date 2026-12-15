from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import (
    eitc_section_911_eligible,
    federal_eitc_tax_unit,
    has_eitc_qualifying_child,
    pro_forma_federal_eitc,
)


class federal_eitc_without_age_minimum(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal EITC without age minimum"
    unit = USD
    documentation = (
        "Maryland computes the federal EITC without the minimum age and, from "
        "2020, without the IRC 32(m) SSN limitation. The maximum age, dependent "
        "filer, marital, investment income, section 911 and historical child "
        "identification rules still apply. The calculation uses the federal "
        "credit under any applicable reform and the AGI as filed, without "
        "requiring take-up or filing."
    )
    definition_period = YEAR
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-704&enactments=false",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec32.htm",
        # Former IRC 32(c)(1)(F).
        "https://www.govinfo.gov/content/pkg/USCODE-2020-title26/pdf/USCODE-2020-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec32.pdf#page=2",
        # PDF pages 6, 17–18.
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=6",
        # 2025 Maryland Resident Booklet, Instruction 18.
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=22",
    )
    defined_for = StateCode.MD

    def formula(tax_unit, period, parameters):
        # Md. Code Tax-Gen. § 10-704(c)(3)(i) waives the minimum age and
        # § 32(m) for "an individual without a qualifying child". The waiver
        # of § 32(m) starts in 2020.
        federal = federal_eitc_tax_unit(tax_unit, period)
        person = federal.members
        has_child = has_eitc_qualifying_child(federal, period)
        # Read by path so state reforms can branch on age limits.
        eligibility = parameters.gov.irs.credits.eitc.eligibility
        max_age = eligibility.age.max(period)
        is_filer_or_spouse = ~person("is_tax_unit_dependent", period)
        # The federal parameter is the oldest eligible age in completed years,
        # so a filer aged 64.5 has not attained age 65.
        below_max_age = np.floor(person("age", period)) <= max_age
        # IRC § 32(c)(1)(A)(ii)(III) bars a childless filer if the filer or
        # either spouse can be claimed, subject to the filing exception.
        dependent_filer = federal(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        childless_eligible = (
            federal.any(below_max_age & is_filer_or_spouse) & ~dependent_filer
        )
        demographic_eligible = has_child | childless_eligible
        # Former IRC 32(c)(1)(F) barred a parent if no qualifying child
        # could be counted. From 2021, identification affects only the
        # amount under 32(c)(3)(D), and the parent faces no age test.
        if eligibility.qualifying_child_without_identification_bar(period):
            no_child_counted = federal("eitc_child_count", period) == 0
            demographic_eligible &= ~(has_child & no_child_counted)
        # Instruction 18 requires an otherwise eligible filer. Both the
        # section 911 bar (§ 32(c)(1)(C)) and marital test (§ 32(d)) remain.
        eligible = (
            federal("eitc_investment_income_eligible", period)
            & federal("filer_meets_eitc_identification_requirements", period)
            & federal("eitc_marital_eligible", period)
            & eitc_section_911_eligible(federal, period)
            & demographic_eligible
        )
        return pro_forma_federal_eitc(federal, period, "md_pro_forma_eitc", eligible)
