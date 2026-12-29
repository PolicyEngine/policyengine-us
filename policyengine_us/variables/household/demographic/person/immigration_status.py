from policyengine_us.model_api import *


class ImmigrationStatus(Enum):
    CITIZEN = "Citizen"
    LEGAL_PERMANENT_RESIDENT = "Legal Permanent Resident"
    REFUGEE = "Refugee"
    ASYLEE = "Asylee"
    DEPORTATION_WITHHELD = "Deportation Withheld"
    CUBAN_HAITIAN_ENTRANT = "Cuban/Haitian Entrant"
    CONDITIONAL_ENTRANT = "Conditional Entrant"
    PAROLED_ONE_YEAR = "Paroled for at Least One Year"
    UNDOCUMENTED = "Undocumented"
    DACA = "Deferred Action for Childhood Arrivals"
    TPS = "Temporary Protected Status"
    COFA_RESIDENT = "Lawful U.S. resident under a Compact of Free Association"
    T_STATUS_OR_PRIMA_FACIE_APPLICATION = (
        "T nonimmigrant status or qualifying prima facie pending T application"
    )
    # 8 U.S.C. § 1641(c)(1)–(3) requires a qualifying petition and an agency
    # finding that the abuse is substantially connected to the need for this benefit.
    # The abuser must live outside the survivor's household and family eligibility unit.
    QUALIFIED_BATTERED_NONCITIZEN = (
        "Battered noncitizen or family member qualified for this benefit"
    )
    NONIMMIGRANT = (
        "Valid nonimmigrant status outside the qualified noncitizen categories"
    )
    ASYLUM_APPLICANT = "Pending asylum application"


class immigration_status(Variable):
    value_type = Enum
    entity = Person
    possible_values = ImmigrationStatus
    default_value = ImmigrationStatus.CITIZEN
    definition_period = YEAR
    label = "U.S. immigration status as an enumeration type"
    documentation = (
        "Use NONIMMIGRANT for a person maintaining valid nonimmigrant status, "
        "such as a student or temporary worker. Use the dedicated T status "
        "category for a person with qualifying T status. Use ASYLUM_APPLICANT "
        "for a pending applicant whose eligibility depends on that application, "
        "and supply any asylum-based employment authorization and pending days "
        "as of the start of the year. Use ASYLEE once asylum is granted. "
        "For Medicaid and CHIP, the model assumes a NONIMMIGRANT child or "
        "pregnant person meets state residency requirements. State programs "
        "that cover undocumented residents also cover an ASYLUM_APPLICANT "
        "without lawful presence. California also applies its age and pregnancy "
        "rules to already enrolled visa holders and asylum applicants with "
        "work permits, who can keep Medi-Cal during the 2026 enrollment freeze."
    )

    def formula(person, period, parameters):
        status_str = person("immigration_status_str", period).decode_to_str()
        # Use PolicyEngine's Enum encode method
        return ImmigrationStatus.encode(status_str)
