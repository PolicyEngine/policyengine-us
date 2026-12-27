from policyengine_us.model_api import *

# Dollars, for comparisons with a limit only. See whole_cents for where each is
# safe.
TOLERANCE = 0.00019
GROSS_INCOME_TOLERANCE = 0.0004


def whole_cents(amount, tolerance=TOLERANCE):
    """A monthly dollar amount as a number of whole cents, half a cent going up.

    Use it only to compare an amount with a limit, never to work out a payment.

    The model stores amounts as float32, so $599.94 a year can come out just
    above or just below $49.995 a month, depending on how many sources it is
    split across. The tolerance makes an exact half cent go up either way.

    It must exceed the storage error, and an amount one step below a half cent
    must still go down. Yearly cents make monthly amounts move in steps of 1/12
    cent ($0.00083). Counting half of earnings makes that 1/24 cent ($0.00042),
    and splitting a couple's SSI makes it 1/48 cent ($0.00021).

    Safe range for each comparison, measured for up to five income sources:
    - SSI receipt and SSI shortfall for all living arrangements:
      the SSI left over is the difference of two amounts near $1,000.
      At $12,167.94 of yearly Social Security the measured error was $0.000056,
      less than the $0.00019 tolerance. Outside a facility the annual check
      in _ssi_payable.py also determines whether SSI is payable.
    - Need, one person: safe up to $900 a month before disregards, where the
      error reaches $0.00018. Near $1,160 it can reach $0.00022, so an exact
      half cent under the need can, rarely, still count as under it.
    - Need, couples with earnings: not always safe. 1/48-cent steps leave room
      for only $0.00002 of error, and SSI near $745 is stored with more. Income
      1/48 cent below the half cent under the need can, rarely, count as equal
      to it. That person gets $0 instead of about half a cent a month.
    - Gross income, with GROSS_INCOME_TOLERANCE and in 1/12-cent steps only:
      safe up to about $1,900 a month. At the $2,982 limit the error can reach
      $0.00065, so the two yearly totals next to the half cent above it
      ($35,784.05 and $35,784.06) can, rarely, round the wrong way when split
      across several sources. A total exactly at the limit always passes,
      because it is far from a half cent.
    """
    dollars = np.asarray(amount, dtype=np.float64)
    return np.floor((dollars + tolerance) * 100 + 0.5)
