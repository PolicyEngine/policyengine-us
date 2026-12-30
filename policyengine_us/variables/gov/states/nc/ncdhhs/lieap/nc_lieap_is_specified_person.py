from policyengine_us.model_api import *


class nc_lieap_is_specified_person(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.NC
    label = "Specified person for the North Carolina LIEAP medical deduction"
    documentation = (
        "Whether the manual gives this person the standard medical deduction: "
        "age 60 or over, or one of eight benefits or statuses. With no answer, "
        "the model uses age and SNAP's disability definition. SNAP counts "
        "federal and military disability retirement, which the manual doesn't "
        "name, so for a person with it the model uses the manual's list in "
        "medical_deduction_programs. That list has no entry for a railroad "
        "pension with Medicare, Federal Employees' Compensation Act payments "
        "for a permanent disability, or Medicaid based on disability. Enter yes "
        "here for a person with one of them. Whoever enters this variable for "
        "one person has to enter it for every person in the run: once one "
        "person has an entry, everybody without one reads as false instead of "
        "getting the calculated value (policyengine-core issue 810)."
    )
    reference = (
        # Section 300.09 B.4.a (page 13).
        "https://policies.ncdhhs.gov/wp-content/uploads/EP-300-5.1.2026.pdf#page=13",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.lieap
        # receives_ssi is monthly, so any month of the year counts. Each entry is
        # tested alone.
        on_manual_list = np.logical_or.reduce(
            [
                any_month(person, period, [program])
                for program in p.medical_deduction_programs
            ]
        )
        disabled = where(
            person(
                "receives_permanent_federal_or_military_disability_retirement", period
            ),
            on_manual_list,
            person("is_usda_disabled", period),
        )
        return (person("age", period) >= p.elderly_age) | disabled
