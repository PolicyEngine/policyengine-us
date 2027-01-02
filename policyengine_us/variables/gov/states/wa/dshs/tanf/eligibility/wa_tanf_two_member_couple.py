from policyengine_us.model_api import *
from policyengine_us.tools.marital_units import couples_by_household


class WATANFTwoMemberCouple(Enum):
    NONE = "Not a couple"
    STATED = "A couple by marital unit, family marriage entry, tax role or joint return"
    BY_AGES = "A couple that only the ages suggest"


class wa_tanf_two_member_couple(Variable):
    value_type = Enum
    entity = SPMUnit
    label = "Whether a Washington family of two is a married couple"
    documentation = (
        "The income of a pregnant applicant's spouse counts for TANF and SFA and "
        "that of an unmarried partner doesn't. Another home's entries can change "
        "the couples that the model finds without marital units, so each home is "
        "looked at by itself. Many formulas ask for this every month, so it is "
        "worked out once a year."
    )
    definition_period = YEAR
    defined_for = StateCode.WA
    possible_values = WATANFTwoMemberCouple
    default_value = WATANFTwoMemberCouple.NONE
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0100",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0130",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        row = np.arange(person.count)
        couples = couples_by_household(spm_unit.simulation)
        if couples is None:
            marital = person.marital_unit
            spouse = where(marital.nb_persons() == 2, marital.sum(row) - row, -1)
            spouse = spouse.astype(int)
            by_ages = marital("is_couple_inferred_from_ages", period)
        else:
            # A chart repeats the people in the same order.
            rows, guessed = couples
            start = row // len(rows) * len(rows)
            repeats = person.count // len(rows)
            spouse = np.tile(rows, repeats)
            spouse = where(spouse >= 0, spouse + start, -1)
            by_ages = np.tile(guessed, repeats)
        unit = person.spm_unit.reference_entity.members_entity_id
        together = (spouse >= 0) & (unit[spouse] == unit)
        couple = (spm_unit.nb_persons() == 2) & spm_unit.all(together)
        simulation = spm_unit.simulation
        situation = getattr(simulation, "situation_input", None) or getattr(
            simulation, "_ltss_builder_input", None
        )
        if (
            situation
            and "marital_units" not in situation
            and has_input_for_period(simulation, "is_married", period)
        ):
            # Separate returns can hide an explicit marriage. Check that
            # both family members belong to this assistance unit.
            family = person.family
            stated = (spm_unit.nb_persons() == 2) & spm_unit.all(
                (family.nb_persons() == 2)
                & (family.min(unit) == family.max(unit))
                & family("is_married", period)
                & ~person("is_separated", period)
            )
            couple |= stated
            by_ages = by_ages & ~stated[unit]
        return select(
            [couple & spm_unit.any(by_ages), couple],
            [WATANFTwoMemberCouple.BY_AGES, WATANFTwoMemberCouple.STATED],
            default=WATANFTwoMemberCouple.NONE,
        )
