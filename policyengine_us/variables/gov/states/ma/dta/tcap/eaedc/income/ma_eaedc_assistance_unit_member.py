from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    children_in_home,
    income_if_alone,
    lowest_in_unit,
    meets_status_rule,
)


class ma_eaedc_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Massachusetts EAEDC assistance unit"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "Reported membership overrides inference. A caretaker family is the "
        "unrelated dependent children, their siblings and one caretaker. "
        "Each elderly or disabled head or spouse, and the carer of a disabled "
        "dependent, is a unit of one. A household with both gets whichever "
        "pays more, and the members are the people whose grants are paid. "
        "A reported size above one, or two or more people reported as "
        "included, keeps one unit with a joint income. "
        "A caretaker or a carer is an adult head or spouse of the tax unit of "
        "the person they care for. When there are several, take the one who "
        "gives the unit the lowest countable income. "
        "The model pays one program for each household, and either the "
        "caretaker family or the separate applicants. "
        "106 CMR 704.435(A)(1)(b) lets an EAEDC family live with a TAFDC unit "
        "that owes it no support, so wards beside a TAFDC family could have "
        "a grant of their own, which the model leaves out. "
        "Without an identifiable category, keep the SPM unit for the income "
        "test. An undocumented person is a member only when reported as one."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-310",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-703-700",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-435",
    )

    def formula(person, period, parameters):
        unit = person.spm_unit
        report = person("ma_eaedc_reported_assistance_unit_membership", period)
        family = person("ma_eaedc_caretaker_family_member", period)
        separate = person("ma_eaedc_separate_applicant", period)
        # Without separate applicants, a reported size above one keeps every
        # elderly or disabled applicant in one unit. Two or more reported
        # members are the unit, without anyone else.
        included = report == report.possible_values.INCLUDED
        applicant = person("ma_eaedc_elderly_or_disabled_applicant", period)
        joint_applicants = applicant & (unit.sum(included) <= 1)
        status_eligible = meets_status_rule(person, period)
        can_join = status_eligible & ~person("is_ssi_eligible", period)
        disabled_dependent = person("ma_eaedc_eligible_disabled_dependent", period)
        # One carer is the unit when a report keeps carers from applying alone.
        carer = lowest_in_unit(
            person,
            person("ma_eaedc_carer_applicant", period),
            income_if_alone(person, period, parameters),
            unit,
        )
        # A TAFDC dependent child rules out the caretaker family, whatever the
        # income. The wards stay the unit for the income test when nobody else
        # can apply.
        ward, children, tafdc_child = children_in_home(person, period)
        # Separate applicants are empty when the caretaker family pays as much.
        # Determine the category before applying individual membership reports.
        inferred = np.select(
            [
                unit.any(separate),
                unit.any(family),
                unit.any(applicant),
                unit.any(disabled_dependent),
                unit.any(ward) & unit.any(tafdc_child),
            ],
            [
                separate,
                family,
                joint_applicants,
                carer,
                children & can_join & ~tafdc_child,
            ],
            default=status_eligible,
        )
        return where(
            report == report.possible_values.UNSPECIFIED,
            inferred,
            report == report.possible_values.INCLUDED,
        )
