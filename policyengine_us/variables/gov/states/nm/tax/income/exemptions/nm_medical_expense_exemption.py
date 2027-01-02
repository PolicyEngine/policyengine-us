from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income.exemptions._cents import cents

# Parts of the return's expenses that a caller can supply without the subtotal.
RETURN_LEVEL_PARTS = [
    "itemized_medical_expenses_applied_exclusion",
    "itemized_medical_expenses_long_term_care_premiums",
]


class nm_medical_expense_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico unreimbursed medical expense care exemption"
    definition_period = YEAR
    reference = (
        # NMSA 7-2-2(I) and 7-2-5.9(A) (PDF pages 18, 41).
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/856ebf4b-3814-49dd-8631-ebe579d6a42b/Personal%20Income%20Tax.pdf#page=18",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/0558a902-6362-47ca-8e3b-7cca3bc69b9d/2025%20PIT%20Packet_Final.pdf#page=50",
        # Medical expenses paid from community funds.
        "https://www.irs.gov/pub/irs-prior/p555--2024.pdf#page=7",
    )
    defined_for = StateCode.NM

    documentation = (
        "Each head or spouse aged 65 or older gets the exemption when their own "
        "payments exceed the threshold; spouses' payments are not pooled. "
        "Payments are gross unreimbursed costs, including premiums deducted "
        "through the federal self-employed health insurance ALD. "
        "nm_estimated_medical_expenses_paid derives them from the person-level "
        "inputs up to federal limits. The exemption includes the full "
        "qualified long-term care premiums that are entered for a person; a "
        "supplied total counts as given. One exemption also stands if a "
        "filer's own health insurance premiums and an equal share of the "
        "couple's other expenses exceed the threshold, as when a couple pays "
        "from community funds. If only one filer is 65 or older, that filer may "
        "have paid for everything but the other's health insurance premiums. So "
        "one exemption also stands if the return's expenses pass two separate "
        "tests. They must exceed the threshold without those premiums and with "
        "long-term care premiums in full. They must also exceed it with those "
        "premiums and with long-term care premiums only up to federal limits. "
        "A filer's "
        "nm_qualifying_medical_expenses_paid for the tax "
        "year replaces them; if only one spouse reports it, the other paid the "
        "rest of the return's expenses, and at least their own health insurance "
        "premiums. A caller-supplied itemized_medical_expenses, plus any "
        "itemized_medical_expenses_applied_exclusion, sets the return's "
        "expenses. If they exceed what the filers' own inputs explain, nobody "
        "knows who paid the balance, so it counts for only one filer, if it "
        "qualifies one. If they fall short, each exemption still needs its own "
        "expenses above the threshold after reserving the other filer's "
        "recorded health insurance premiums. "
        "This assumes qualifying costs were funded from income included in AGI."
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        simulation = tax_unit.simulation
        p = parameters(
            period
        ).gov.states.nm.tax.income.exemptions.unreimbursed_medical_care_expense
        # NMSA 7-2-5.9(A) allows the exemption to "any individual sixty-five
        # years of age or older" for expenses "paid by the individual for that
        # individual or for the individual's spouse or dependent", and 7-2-2(I)
        # defines an individual as a natural person. So each spouse tests their
        # own payments, and a dependent aged 65 or older does not qualify the
        # return.
        # Candidate: us-nm:medical-exemption-two-qualifying-spouses
        filer = person("is_tax_unit_head_or_spouse", period)
        eligible_filer = filer & (person("age", period) >= p.age_eligibility)
        # NMSA 7-2-5.9(A) requires expenses that "exceed twenty-eight thousand
        # dollars ($28,000)", but the PIT-ADJ line 18 instructions say expenses
        # "of $28,000 or more" qualify. The model follows the statute, so
        # expenses of exactly $28,000 do not qualify.
        threshold = cents(p.min_expenses)

        # All amounts below are in cents. A couple's equal shares of a
        # dependent's care can end in half a cent.
        estimated = person("nm_estimated_medical_expenses_paid", period)
        paid = cents(2 * estimated) / 2
        within_federal_limits = np.round(tax_unit.sum(paid))
        # NMSA 7-2-5.9(B)(4)(d) includes qualified long-term care insurance
        # without the age limits in IRC 213(d)(10). Restore only the excess,
        # sharing the premiums of every other member as
        # nm_estimated_medical_expenses_paid does.
        excess = max_(
            cents(person("long_term_health_insurance_premiums", period))
            - cents(person("eligible_long_term_care_premiums", period)),
            0,
        )
        dependent_excess = tax_unit.sum(~filer * excess)
        paid += filer * (
            excess + tax_unit.project(dependent_excess / max_(tax_unit.sum(filer), 1))
        )
        explained = np.round(tax_unit.sum(paid))
        # A supplied subtotal counts even at zero. If only a part of it is
        # supplied, Core stores zero for each return that leaves the part
        # blank beside a return that enters it. So a zero part doesn't replace
        # what the filers' own inputs explain.
        supplied = has_input_for_period(simulation, "itemized_medical_expenses", period)
        for name in RETURN_LEVEL_PARTS:
            if has_input_for_period(simulation, name, period):
                supplied = supplied | (tax_unit(name, period) != 0)
        # Restore the premiums that the federal subtotal leaves out.
        return_level = cents(tax_unit("itemized_medical_expenses", period)) + cents(
            tax_unit("itemized_medical_expenses_applied_exclusion", period)
        )
        total = where(supplied, return_level, explained)
        # Nobody knows who paid a supplied total's balance: count it for one
        # filer whom it qualifies.
        balance = max_(total - explained, 0)
        # A supplied total may be smaller than the recorded costs. Premiums
        # tied to the other payer cannot also support this filer's exemption.
        premiums = filer * cents(
            person("medical_expense_health_insurance_premiums", period)
        )
        available = tax_unit.project(total - tax_unit.sum(premiums)) + premiums
        can_qualify = eligible_filer & (available > threshold)
        qualifies = can_qualify & (paid > threshold)
        qualifies_with_balance = can_qualify & (
            paid + tax_unit.project(balance) > threshold
        )
        # Nobody entered who paid for the care. New Mexico is a community
        # property state, and a couple's medical expenses "paid from community
        # funds" count equally for both spouses (IRS Publication 555, PDF page
        # 7). So one exemption also stands if a filer's own premiums and an
        # equal share of all the care exceed the threshold.
        care = max_(total - tax_unit.sum(premiums), 0)
        shared = premiums + tax_unit.project(care / max_(tax_unit.sum(filer), 1))
        # The ruling above is on two spouses aged 65 or older. If only one is, that
        # spouse may have paid for everything that can_qualify leaves them, and
        # PIT-ADJ line 18 asks about the couple's total. So while nobody enters who
        # paid, one exemption stands if that total, within the federal limits on
        # long-term care premiums, exceeds the threshold.
        only_senior = tax_unit.sum(eligible_filer) == 1
        on_return = where(supplied, return_level, within_federal_limits)
        qualifies_shared = can_qualify & (
            (shared > threshold)
            | tax_unit.project(only_senior & (on_return > threshold))
        )
        from_inputs = min_(
            max_(
                tax_unit.sum(qualifies)
                + tax_unit.any(qualifies_with_balance & ~qualifies),
                tax_unit.any(qualifies_shared),
            ),
            # Each exemption needs its own expenses, a cent or more above the
            # threshold. A negative total gives none.
            np.floor(max_(total, 0) / (threshold + 1)),
        )

        # Only reports for this tax year establish who paid the expenses.
        report = person("nm_qualifying_medical_expenses_paid", period)
        has_report = (
            filer
            & (report >= 0)
            & has_input_for_period(
                simulation, "nm_qualifying_medical_expenses_paid", period
            )
        )
        reported = has_report * cents(report)
        # One spouse's report leaves the rest of the expenses to the other, who
        # paid at least the health insurance premiums recorded on them.
        rest = max_(
            premiums,
            tax_unit.project(total - tax_unit.sum(reported)),
        )
        from_reports = tax_unit.sum(
            eligible_filer & (where(has_report, reported, rest) > threshold)
        )
        exemptions = where(tax_unit.any(has_report), from_reports, from_inputs)
        # Neither 7-2-5.9 nor the PIT-ADJ line 18 instructions halve the
        # exemption for married individuals filing separately. Sections that
        # do, such as the 65+ medical care credit (7-2-18.13(B)) and the organ
        # donation deduction (7-2-36(B), the next PIT-ADJ line), say so.
        return exemptions * p.amount
