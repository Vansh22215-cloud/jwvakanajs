# H020 - BUY the option or SELL the opposite one? (SEMI-SYNTHETIC prices; pre-registered)

NIFTY, 1 lot, nearest expiry, entry 13:30, index stop, 15:15 exit, net loss cap Rs 1,264, 0.5% spread each side, full charges. Pricer gate: NOT MET (no days-to-expiry split yet). IV is constant within the day (no vega P&L) - see prereg.

### LIVE H014 signals (expiry / pre-expiry days)

| Signal side | Structure | n | Rs/trade (5..95% CI) | total | win % | max DD | worst | avg premium (+credit/-debit) | margin | minus BUY leg, paired (CI) | 2019-22 / 2023-26 diff | stress diff | no-cap Rs/trade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BEARISH | BUY 1-ITM (live) | 10 | +141 (-1,043..+1,424) | +1,407 | 30 | 4,567 | -1,277 | -8,275 | premium only | - | - | - | +92 |
| BEARISH | SELL 1-ITM opposite | 10 | -44 (-1,018..+1,052) | -441 | 30 | 4,545 | -1,295 | +7,940 | ~Rs 1-1.5 lakh (est.) | -185 (-448..+28) | -63 / -671 | -369 | -151 |
| BEARISH | SELL ATM opposite | 10 | -173 (-1,018..+774) | -1,732 | 30 | 4,429 | -1,264 | +6,177 | ~Rs 1-1.5 lakh (est.) | -314 (-680..+32) | -171 / -885 | -288 | -3 |
| BEARISH | credit spread (sell ATM, buy 4 strikes out) | 10 | -23 (-774..+790) | -231 | 40 | 2,527 | -1,264 | +4,317 | ~max loss (est.) | -164 (-955..+627) | +141 / -1,381 | -453 | -228 |
| BULLISH | BUY 1-ITM (live) | 12 | +1,116 (-110..+2,346) | +13,389 | 50 | 5,054 | -1,264 | -7,430 | premium only | - | - | - | +541 |
| BULLISH | SELL 1-ITM opposite | 12 | +1,154 (-260..+2,752) | +13,847 | 42 | 5,054 | -1,264 | +8,456 | ~Rs 1-1.5 lakh (est.) | +38 (-760..+1,015) | -490 / +1,095 | +282 | +1,164 |
| BULLISH | SELL ATM opposite | 12 | +678 (-582..+2,000) | +8,135 | 42 | 5,054 | -1,264 | +6,594 | ~Rs 1-1.5 lakh (est.) | -438 (-1,294..+479) | -973 / +631 | -186 | +935 |
| BULLISH | credit spread (sell ATM, buy 4 strikes out) | 12 | +322 (-571..+1,388) | +3,867 | 50 | 5,054 | -1,264 | +4,118 | ~max loss (est.) | -794 (-1,654..+80) | -924 / -532 | -572 | +330 |

Owner's book (BUY CE on bullish + SELL CE on bearish) vs live book (buy CE / buy PE), n = 22: +589 (-208..+1,429) vs +673 (-164..+1,554); paired -84 (-206..+14); total +12,949 vs +14,796; max DD 8,336 vs 8,358.

### WHEN - LIVE H014 signals (expiry / pre-expiry days): SELL 1-ITM opposite minus BUY 1-ITM, Rs per trade (paired)

| Split | Bucket | n | sell - buy (CI) | buy Rs/trade | sell Rs/trade | spread - buy |
|---|---|---|---|---|---|---|
| days to expiry | expiry day | 5 | +1,131 (+0..+3,393) | +921 | +2,052 | -66 |
| days to expiry | 1 day | 15 | -357 (-708..-64) | +185 | -172 | -391 |
| days to expiry | 2+ days | 2 | -844 (-1,053..-635) | +3,710 | +2,866 | -2,484 |
| VIX at entry | low VIX | 8 | +252 (-719..+1,727) | +1,793 | +2,045 | -950 |
| VIX at entry | mid VIX | 7 | -490 (-1,201..+38) | +255 | -235 | -462 |
| VIX at entry | high VIX | 7 | +3 (+0..+9) | -191 | -188 | -47 |
| index move after entry (afterwards) | against | 9 | -2 (-9..+3) | -1,265 | -1,267 | +2 |
| index move after entry (afterwards) | 0-0.3% with | 3 | +93 (+7..+179) | -528 | -435 | +82 |
| index move after entry (afterwards) | >0.3% with | 10 | -165 (-1,108..+1,071) | +2,777 | +2,612 | -1,142 |

### ALL-DAYS trend signals

| Signal side | Structure | n | Rs/trade (5..95% CI) | total | win % | max DD | worst | avg premium (+credit/-debit) | margin | minus BUY leg, paired (CI) | 2019-22 / 2023-26 diff | stress diff | no-cap Rs/trade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BEARISH | BUY 1-ITM (live) | 43 | +131 (-469..+812) | +5,617 | 28 | 9,191 | -1,277 | -8,951 | premium only | - | - | - | +148 |
| BEARISH | SELL 1-ITM opposite | 43 | +26 (-512..+627) | +1,119 | 30 | 9,053 | -1,357 | +9,500 | ~Rs 1-1.5 lakh (est.) | -105 (-218..-9) | -76 / -170 | -181 | -123 |
| BEARISH | SELL ATM opposite | 43 | -92 (-572..+450) | -3,945 | 30 | 12,566 | -1,264 | +7,673 | ~Rs 1-1.5 lakh (est.) | -222 (-378..-86) | -206 / -261 | -202 | -111 |
| BEARISH | credit spread (sell ATM, buy 4 strikes out) | 43 | -232 (-552..+99) | -9,994 | 30 | 14,030 | -1,264 | +4,859 | ~max loss (est.) | -363 (-789..-9) | -357 / -376 | -469 | -141 |
| BULLISH | BUY 1-ITM (live) | 30 | +1,423 (+537..+2,403) | +42,695 | 60 | 2,527 | -1,264 | -8,723 | premium only | - | - | - | +1,406 |
| BULLISH | SELL 1-ITM opposite | 30 | +1,101 (+326..+1,948) | +33,018 | 57 | 3,623 | -1,264 | +9,497 | ~Rs 1-1.5 lakh (est.) | -323 (-752..+163) | -625 / +131 | -215 | +1,265 |
| BULLISH | SELL ATM opposite | 30 | +819 (+157..+1,528) | +24,561 | 57 | 3,634 | -1,264 | +7,886 | ~Rs 1-1.5 lakh (est.) | -604 (-1,073..-131) | -939 / -103 | -487 | +1,083 |
| BULLISH | credit spread (sell ATM, buy 4 strikes out) | 30 | +352 (-76..+827) | +10,571 | 60 | 2,527 | -1,264 | +4,303 | ~max loss (est.) | -1,071 (-1,814..-387) | -1,121 / -996 | -1,019 | +348 |

Owner's book (BUY CE on bullish + SELL CE on bearish) vs live book (buy CE / buy PE), n = 73: +600 (+96..+1,140) vs +662 (+139..+1,227); paired -62 (-128..-5); total +43,814 vs +48,312; max DD 7,166 vs 7,328.

### WHEN - ALL-DAYS trend signals: SELL 1-ITM opposite minus BUY 1-ITM, Rs per trade (paired)

| Split | Bucket | n | sell - buy (CI) | buy Rs/trade | sell Rs/trade | spread - buy |
|---|---|---|---|---|---|---|
| days to expiry | expiry day | 5 | +1,131 (+0..+3,393) | +921 | +2,052 | -66 |
| days to expiry | 1 day | 15 | -357 (-708..-64) | +185 | -172 | -391 |
| days to expiry | 2+ days | 53 | -273 (-465..-112) | +772 | +499 | -784 |
| VIX at entry | low VIX | 25 | +56 (-262..+524) | +680 | +736 | -477 |
| VIX at entry | mid VIX | 24 | -138 (-270..-14) | +623 | +484 | -567 |
| VIX at entry | high VIX | 24 | -511 (-938..-133) | +682 | +171 | -925 |
| index move after entry (afterwards) | against | 31 | -9 (-27..+6) | -1,165 | -1,174 | +137 |
| index move after entry (afterwards) | 0-0.3% with | 13 | +26 (-63..+105) | +244 | +270 | -287 |
| index move after entry (afterwards) | >0.3% with | 29 | -491 (-956..+35) | +2,802 | +2,312 | -1,664 |

### CONTROL: coin-flip direction every day

| Signal side | Structure | n | Rs/trade (5..95% CI) | total | win % | max DD | worst | avg premium (+credit/-debit) | margin | minus BUY leg, paired (CI) | 2019-22 / 2023-26 diff | stress diff | no-cap Rs/trade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BEARISH | BUY 1-ITM (live) | 908 | -44 (-142..+67) | -39,530 | 22 | 77,526 | -1,666 | -6,786 | premium only | - | - | - | -36 |
| BEARISH | SELL 1-ITM opposite | 908 | -114 (-193..-29) | -103,178 | 23 | 126,763 | -2,157 | +7,316 | ~Rs 1-1.5 lakh (est.) | -70 (-119..-22) | -139 / +3 | -69 | -147 |
| BEARISH | SELL ATM opposite | 908 | -102 (-168..-30) | -92,480 | 25 | 112,204 | -1,712 | +5,528 | ~Rs 1-1.5 lakh (est.) | -58 (-118..-3) | -138 / +27 | -38 | -122 |
| BEARISH | credit spread (sell ATM, buy 4 strikes out) | 908 | -175 (-220..-128) | -159,306 | 25 | 161,315 | -1,539 | +3,768 | ~max loss (est.) | -132 (-210..-59) | -211 / -47 | -157 | -193 |
| BULLISH | BUY 1-ITM (live) | 859 | -87 (-184..+10) | -74,916 | 25 | 95,335 | -1,335 | -7,575 | premium only | - | - | - | -92 |
| BULLISH | SELL 1-ITM opposite | 859 | -80 (-160..+3) | -69,057 | 28 | 89,259 | -1,521 | +6,834 | ~Rs 1-1.5 lakh (est.) | +7 (-33..+48) | -42 / +53 | +15 | -102 |
| BULLISH | SELL ATM opposite | 859 | -57 (-125..+15) | -48,636 | 30 | 81,996 | -1,366 | +5,249 | ~Rs 1-1.5 lakh (est.) | +31 (-26..+87) | -49 / +106 | +54 | -85 |
| BULLISH | credit spread (sell ATM, buy 4 strikes out) | 859 | -135 (-184..-85) | -116,039 | 28 | 126,037 | -1,266 | +3,322 | ~max loss (est.) | -48 (-117..+20) | -98 / -1 | -68 | -145 |

Owner's book (BUY CE on bullish + SELL CE on bearish) vs live book (buy CE / buy PE), n = 1767: -101 (-164..-36) vs -65 (-135..+7); paired -36 (-63..-11); total -178,094 vs -114,446; max DD 191,734 vs 138,542.

### WHEN - CONTROL: coin-flip direction every day: SELL 1-ITM opposite minus BUY 1-ITM, Rs per trade (paired)

| Split | Bucket | n | sell - buy (CI) | buy Rs/trade | sell Rs/trade | spread - buy |
|---|---|---|---|---|---|---|
| days to expiry | expiry day | 266 | +448 (+315..+586) | -271 | +177 | +411 |
| days to expiry | 1 day | 369 | -149 (-204..-96) | -34 | -183 | -172 |
| days to expiry | 2+ days | 1132 | -108 (-144..-78) | -26 | -134 | -183 |
| VIX at entry | low VIX | 589 | -12 (-50..+24) | -117 | -129 | -38 |
| VIX at entry | mid VIX | 588 | -31 (-85..+25) | -3 | -34 | -127 |
| VIX at entry | high VIX | 589 | -55 (-128..+12) | -74 | -129 | -108 |
| index move after entry (afterwards) | against | 916 | +32 (+20..+45) | -859 | -827 | +251 |
| index move after entry (afterwards) | 0-0.3% with | 535 | +153 (+107..+203) | -69 | +84 | +103 |
| index move after entry (afterwards) | >0.3% with | 316 | -535 (-686..-391) | +2,243 | +1,708 | -1,412 |
