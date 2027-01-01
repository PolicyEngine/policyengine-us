from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class wi_unemployment_lived_with_spouse(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Married and lived with spouse during the tax year for Wisconsin unemployment compensation taxation"
    documentation = (
        "For a married taxpayer not filing jointly, including a married head "
        "of household, set to true if they were married at the close of the "
        "tax year for tax purposes and lived with their spouse at any time "
        "during the year. Temporary absences from a shared home do not count "
        "as living apart. Defaults to true when the spouses share a household "
        "and marital unit, when cohabitating_spouses is true, or when a "
        "separated filer reports that they did not live apart for the last "
        "six months. If the filer leaves that question blank, the spouse's "
        "own no also establishes a shared home. Otherwise defaults to false, "
        "which keeps the "
        "$12,000 base. A filer under a decree of divorce or separate "
        "maintenance is unmarried at the close of the year, so it also "
        "defaults to false for them. Set directly for other spouses who lived "
        "together earlier in the year. A married parent who counts as unmarried "
        "because they qualify as head of household should answer no."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/8",
        "https://www.govinfo.gov/content/pkg/CFR-2024-title26-vol2/xhtml/CFR-2024-title26-vol2-sec1-85-1.html",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleSB-Inst.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        separated = tax_unit.any(filer & person("is_separated", period))
        # A decree makes the filer unmarried for the whole year, even if the
        # spouses shared a home before it.
        unmarried_by_decree = tax_unit.any(
            filer & person("is_separated_under_decree", period)
        )
        name = "eitc_spouses_lived_apart_last_six_months"
        lived_apart = tax_unit(name, period)
        simulation = tax_unit.simulation
        if separated.any() and has_input_for_period(simulation, name, period):
            # Core fills blanks with false when another return answers.
            # Only the filer's own no or, for a blank, the spouse's own no
            # establishes that the spouses shared a home.
            situation = getattr(simulation, "situation_input", None) or getattr(
                simulation, "_ltss_builder_input", None
            )
            records = (situation or {}).get("tax_units")
            # A later array answers every return, even if its values match
            # the original answers with blanks filled in as false.
            later = getattr(simulation.get_holder(name), "_ltss_set_inputs", None) or ()
            replaced = any(set_period == period for _, set_period in later)
            if records and not replaced and tax_unit.count % len(records) == 0:
                default = (
                    getattr(simulation, "_ltss_builder_default_period", None)
                    or simulation.default_input_period
                )
                original = [
                    _answer_for_year(record.get(name), period, default)
                    for record in records.values()
                ]
                repeats = tax_unit.count // len(records)
                # A direct array with no recorded answers supplies every row.
                supplied = np.array([value is not None for value in original])
                if supplied.any() and np.array_equal(
                    lived_apart, np.tile(np.asarray(original, dtype=bool), repeats)
                ):
                    supplied = np.tile(supplied, repeats)
                    # A dependent spouse's return speaks for the claiming
                    # parent. Only a head or spouse can answer for this pair.
                    reported_no = filer & tax_unit.project(supplied & ~lived_apart)
                    pair = filer & (person.marital_unit.nb_persons() == 2)
                    spouse_no = tax_unit.any(
                        pair & person.marital_unit.any(reported_no)
                    )
                    lived_apart = where(supplied, lived_apart, ~spouse_no)
        shared_home_before_separating = separated & ~lived_apart
        # Spouses can share a household and marital unit across tax units.
        has_resident_spouse = _ssi_spouse_index(person, period) >= 0
        lived_together = (
            tax_unit("cohabitating_spouses", period)
            | tax_unit.any(filer & has_resident_spouse)
            | shared_home_before_separating
        )
        return lived_together & ~unmarried_by_decree


def _answer_for_year(answer, period, default):
    if isinstance(answer, dict):
        for key, value in answer.items():
            if (
                value is not None
                and to_period(str(key)).start.year == period.start.year
            ):
                return value
    elif default is not None and to_period(default).start.year == period.start.year:
        return answer
    return None


class wi_unemployment_spouse_residence(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Wisconsin unemployment worksheet spouse residence after filling unanswered returns"
    reference = wi_unemployment_lived_with_spouse.reference

    def formula(tax_unit, period, parameters):
        name = "wi_unemployment_lived_with_spouse"
        answers = tax_unit(name, period)
        simulation = tax_unit.simulation
        if not has_input_for_period(simulation, name, period):
            return answers

        # Core fills omitted rows with false and skips the input's formula.
        # A direct array without individual records supplies every row.
        situation = getattr(simulation, "situation_input", None) or getattr(
            simulation, "_ltss_builder_input", None
        )
        records = (situation or {}).get("tax_units")
        if not records or tax_unit.count % len(records):
            return answers
        default = (
            getattr(simulation, "_ltss_builder_default_period", None)
            or simulation.default_input_period
        )
        original = [
            _answer_for_year(record.get(name), period, default)
            for record in records.values()
        ]
        supplied = np.array([value is not None for value in original])
        if not supplied.any() or supplied.all():
            return answers

        # Axes repeat the original returns in the same order. A mismatch
        # means set_input replaced the entire array. A replacement identical
        # to the false-filled records is indistinguishable from those records.
        repeats = tax_unit.count // len(records)
        if np.any(answers != np.tile(np.asarray(original, dtype=bool), repeats)):
            return answers
        supplied = np.tile(supplied, repeats)

        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        returns = person.tax_unit.reference_entity.members_entity_id
        # Keep a claiming parent's yes for compatibility, but their no
        # cannot rule out a shared home for the dependent spouse.
        pair = filer & (person.marital_unit.nb_persons() == 2)
        partner_answered = tax_unit.any(
            pair
            & person.marital_unit.any((filer & supplied[returns]) | answers[returns])
        )
        # Former IRC 143, via IRC 85(b)(3) as of December 31, 1985, treats
        # qualifying heads of household and spouses under a decree as unmarried.
        decree = person.marital_unit.any(
            filer & person("is_separated_under_decree", period)
        )
        partner_yes = tax_unit.any(
            pair & ~decree & person.marital_unit.any(answers[returns])
        )
        status = tax_unit("filing_status", period)
        # Separation alone defaults the six-month answer to true. Require
        # an entry on this return before disregarding a borrowed yes.
        entered_head = np.array(
            [
                _answer_for_year(record.get("filing_status"), period, default)
                == "HEAD_OF_HOUSEHOLD"
                for record in records.values()
            ]
        )
        entered_apart = np.array(
            [
                _answer_for_year(
                    record.get("eitc_spouses_lived_apart_last_six_months"),
                    period,
                    default,
                )
                for record in records.values()
            ],
            dtype=bool,
        )
        separated = tax_unit.any(filer & person("is_separated", period))
        qualifying_parent = (status == status.possible_values.HEAD_OF_HOUSEHOLD) & (
            np.tile(entered_head, repeats)
            | (separated & np.tile(entered_apart, repeats))
        )
        inferred = wi_unemployment_lived_with_spouse.formula(
            tax_unit, period, parameters
        )
        return where(
            supplied,
            answers,
            where(partner_answered, partner_yes & ~qualifying_parent, inferred),
        )
