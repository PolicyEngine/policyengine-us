from policyengine_us.model_api import *


class social_security_retirement_data_year_reported(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Reported Social Security retirement benefit in its data year"
    unit = USD
    documentation = "Pure supplied annual retirement benefit as reported in social_security_retirement_data_year. The data-year projection projects it to the scoring year, or grows it by the average retired-worker benefit for a record the projection does not cover (social_security_retirement_grown). No formula and no uprating, default or other: a file for any scoring year carries it unchanged. A record that also holds a public retirement amount for the scoring year raises an error unless its reported input in the data year is positive and equals this amount, as in a dataset extended from that year. A zero amount beside a data year keeps the record on the reported route. A dataset that stores a data year must store this amount for the scoring year or an earlier year, and every year's file that gives the record the same data year gives the same amount. Store it for calendar years only: an input that core stores for a period other than a calendar year, such as twelve months from July, a month other than January, or two years, raises as it is stored, since core would carry it into later years unchecked. Core stores an input for January alone, or for twelve months from January, as the calendar year's. A masked entry raises as it is stored."
