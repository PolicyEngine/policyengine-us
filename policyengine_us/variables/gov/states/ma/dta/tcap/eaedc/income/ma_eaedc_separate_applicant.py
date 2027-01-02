from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    countable_income_with,
    lowest_in_unit,
    one_person_applicants,
    spouse_in_unit,
)
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.income.ma_eaedc_standard_assistance import (
    one_person_standards,
)


class ma_eaedc_separate_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Person with a Massachusetts EAEDC assistance unit of their own"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "An elderly or disabled person, or the carer of a disabled person, "
        "whose own one-person grant is part of the household's EAEDC. When two "
        "spouses could each apply, both do or one does, whichever pays more. "
        "Both count only when each passes the income test. When nobody in the "
        "household passes, this is the person who comes closest. A household "
        "that also has a caretaker family gets whichever pays more, the "
        "family's grant or the sum of the separate ones, and the family on a "
        "tie or when nobody passes. Nobody is a separate applicant when a "
        "report describes a unit of several people. A reported size of one "
        "leaves one applicant, and none beside a caretaker family."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-310",  # (A)(1), (A)(2), (A)(4)
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-335",  # (B)(1)
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-435",  # (A)(3)(a)
    )

    def formula(person, period, parameters):
        unit = person.spm_unit
        applicant = one_person_applicants(person, period)
        report = person("ma_eaedc_reported_assistance_unit_membership", period)
        included = report == report.possible_values.INCLUDED
        reported_size = unit("ma_eaedc_reported_assistance_unit_size", period)
        # A report of several people describes one unit with a joint income.
        joint = (
            (reported_size > 1)
            | (unit.sum(included) > 1)
            | unit.any(included & ~applicant)
        )
        # A reported unit of one is the person reported as included, if any.
        one_reported = (reported_size == 1) & unit.any(included)
        applicant = applicant & ~joint & (included | ~one_reported)
        nobody_else = np.zeros(person.count, dtype=bool)
        own_income = countable_income_with(person, period, parameters, nobody_else)
        deemed = person("ma_eaedc_deemed_spouse_income", period)
        alone_standard, beside_spouse_standard = one_person_standards(
            person, period, parameters
        )

        def balance(standard, income):
            # Compare whole cents, as the grant does.
            return np.rint(standard * 100) - np.rint(income * 100)

        # A spouse who does not apply deems income. A spouse who applies does not.
        alone = balance(alone_standard, own_income + deemed)
        beside_spouse = balance(beside_spouse_standard, own_income)

        spouse = spouse_in_unit(person, period)
        spouse_row = max_(spouse, 0)
        couple = applicant & (spouse >= 0) & applicant[spouse_row]
        spouse_alone = where(couple, alone[spouse_row], -np.inf)
        # A spouse who is turned down is no longer an applicant.
        both_apply = (
            couple
            & (beside_spouse >= 0)
            & (beside_spouse[spouse_row] >= 0)
            & (beside_spouse + beside_spouse[spouse_row] >= max_(alone, spouse_alone))
        )
        # The ID decides only between two equal grants.
        order = person.get_rank(unit, np.asarray(person.ids), applicant)
        applies_alone = (alone >= 0) & (
            (alone > spouse_alone)
            | ((alone == spouse_alone) & (order < order[spouse_row]))
        )
        passes = applicant & (both_apply | applies_alone)
        closest = lowest_in_unit(person, applicant, -alone / 100, unit)
        separate = where(unit.any(passes) & (reported_size != 1), passes, closest)

        # 704.310(A) makes the unit follow the application, so a household with
        # a caretaker family applies the way that pays more. Nobody is in both.
        family = person("ma_eaedc_caretaker_family_member", period)
        ward = family & person("ma_eaedc_eligible_dependent", period)
        reported_out = report == report.possible_values.EXCLUDED
        # A family whose wards are all reported out does not qualify.
        no_ward_left = unit.any(ward) & ~unit.any(ward & ~reported_out)
        family_grant = np.rint(unit("ma_eaedc_caretaker_family_balance", period) * 100)
        separate_grants = unit.sum(
            where(passes, where(both_apply, beside_spouse, alone), 0)
        )
        separate_pays_more = unit.any(passes) & (
            no_ward_left | (family_grant < 0) | (separate_grants > family_grant)
        )
        # A reported size keeps the caretaker family.
        family_applies = unit.any(family) & ((reported_size > 0) | ~separate_pays_more)
        return separate & ~family_applies
