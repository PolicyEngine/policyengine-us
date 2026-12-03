from policyengine_us.model_api import *


class nj_njhps_member_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Member eligible for New Jersey Health Plan Savings"
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        # PDF pages 8-9, 12: Treasury OTA 1332 addendum (Nov 2021), eligibility
        # criteria (p.8), enhanced schedule bullets (p.9), and Table 2 (p.12).
        "https://www.cms.gov/files/document/1332-ota-methodology-addendum-nj-pass-through.pdf#page=8",
        "https://pub.njleg.gov/bills/2020/AL20/61_.HTM",
        # DOBI FY2026-2027 budget response, p.4: NJHPS continued to 600% FPL
        # in 2026 after the enhanced federal credits lapsed.
        "https://pub.njleg.state.nj.us/publications/budget/governors-budget/2027/dobi_response_2027.pdf#page=4",
    )
    documentation = (
        "A person is a New Jersey Health Plan Savings enrollee when they pay an "
        "ACA marketplace premium, are in the federal premium tax credit tax "
        "family (an interpretation: Treasury's 1332 addendum describes NJHPS "
        "as for enrollees 'otherwise eligible for the Advanced Premium Tax "
        "Credit', and no current New Jersey rule found addresses someone "
        "another taxpayer can claim), do not file a separate return, "
        "and household "
        "income (ACA MAGI per 26 U.S.C. 36B(d)(2)) falls within the 138-600% "
        "FPL NJHPS band. This deliberately does NOT reuse is_aca_ptc_eligible: "
        "that variable embeds the federal 400% FPL income cliff (the PY2026 "
        "baseline sets the ptc_income_eligibility 400% threshold to false, so "
        "is_aca_ptc_eligible is False and aca_ptc is 0 above 400% FPL), which "
        "would drop the 400-600% band that NJHPS covers and that is the single "
        "most PY2026-relevant band because federal APTC is $0 there. Instead "
        "the gate reproduces the Marketplace enrollment test via "
        "pays_aca_premium (TIN, lawful-presence/immigration status, no "
        "ineligible minimum essential coverage, the age-based premium test "
        "and, since policyengine-us #9506, the Medicaid coverage gap) plus "
        "the married-filing-separately exclusion, and substitutes NJHPS's own "
        "138-600% FPL income band for the federal 400% cliff. The coverage-gap "
        "exclusion carried by pays_aca_premium is non-binding here, because "
        "the NJHPS band starts at 138% FPL, above the federal PTC floor the "
        "gap sits under. This mirrors the enrollment-internals pattern used "
        "for the above-400% bands in New Mexico and Washington."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dobi.njhps
        # aca_magi_fraction is a TaxUnit variable read at the person level.
        magi_fraction = person.tax_unit("aca_magi_fraction", period)
        # pays_aca_premium is the Person-level Marketplace enrollment test:
        # TIN, immigration/lawful-presence status, no ineligible minimum
        # essential coverage, the age-based premium requirement and, since
        # policyengine-us #9506, the Medicaid coverage gap. That last piece is
        # the only income component and it cannot bind here: it excludes
        # income under the federal PTC floor of 100% FPL, and within_band
        # already starts at the 138% FPL NJHPS floor.
        pays_premium = person("pays_aca_premium", period)
        # Interpretation: NJHPS goes to enrollees otherwise eligible for APTC
        # (Treasury 1332 addendum), so a person outside the federal tax family
        # (one who can be claimed on another return, or a dependent of a
        # return with such a filer) is not a member; 26 U.S.C. 36B(c)(1)(D)
        # is not one of the income tests NJHPS replaces.
        tax_family_member = person("is_aca_tax_family_member", period)
        fstatus = person.tax_unit("filing_status", period)
        not_separate = fstatus != fstatus.possible_values.SEPARATE
        within_band = (magi_fraction >= p.fpl_floor) & (magi_fraction <= p.fpl_limit)
        return pays_premium & tax_family_member & not_separate & within_band
