# H020 - BUY the option or SELL the opposite one? (SEMI-SYNTHETIC prices; pre-registered)

NIFTY, 1 lot, nearest expiry, entry 13:30, index stop, 15:15 exit, net loss cap Rs 1,264, 0.5% spread each side, full charges. Pricer gate: NOT MET (no days-to-expiry split yet). IV is constant within the day (no vega P&L) - see prereg.

### LIVE H014 signals (expiry / pre-expiry days)

| Signal side | Structure | n | Rs/trade (5..95% CI) | total | win % | max DD | worst | avg premium (+credit/-debit) | margin | minus BUY leg, paired (CI) | 2019-22 / 2023-26 diff | stress diff | no-cap Rs/trade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BEARISH | BUY 1-ITM (live) | 16 | +1,334 (-207..+3,140) | +21,344 | 38 | 5,841 | -1,264 | -6,760 | premium only | - | - | - | +1,482 |
| BEARISH | SELL 1-ITM opposite | 16 | +592 (-243..+1,496) | +9,466 | 44 | 3,791 | -1,309 | +6,644 | ~Rs 1-1.5 lakh (est.) | -742 (-1,959..+244) | -546 / -1,331 | -848 | +729 |
| BEARISH | SELL ATM opposite | 16 | +132 (-505..+826) | +2,109 | 44 | 3,791 | -1,264 | +4,641 | ~Rs 1-1.5 lakh (est.) | -1,202 (-2,744..+63) | -965 / -1,915 | -1,177 | +406 |
| BEARISH | credit spread (sell ATM, buy 4 strikes out) | 16 | +194 (-391..+794) | +3,107 | 50 | 4,721 | -1,264 | +3,271 | ~max loss (est.) | -1,140 (-2,759..+247) | -793 / -2,180 | -1,353 | +238 |
| BULLISH | BUY 1-ITM (live) | 13 | +1,110 (-89..+2,416) | +14,428 | 46 | 6,374 | -1,319 | -6,986 | premium only | - | - | - | +546 |
| BULLISH | SELL 1-ITM opposite | 13 | +672 (-401..+1,859) | +8,738 | 38 | 6,318 | -1,264 | +7,227 | ~Rs 1-1.5 lakh (est.) | -438 (-954..+68) | -606 / -58 | -207 | +767 |
| BULLISH | SELL ATM opposite | 13 | +293 (-553..+1,239) | +3,807 | 38 | 6,318 | -1,264 | +5,438 | ~Rs 1-1.5 lakh (est.) | -817 (-1,490..-222) | -954 / -508 | -581 | +695 |
| BULLISH | credit spread (sell ATM, buy 4 strikes out) | 13 | +251 (-490..+1,030) | +3,262 | 54 | 4,180 | -1,264 | +3,460 | ~max loss (est.) | -859 (-1,685..-86) | -651 / -1,327 | -656 | +261 |

Owner's book (BUY CE on bullish + SELL CE on bearish) vs live book (buy CE / buy PE), n = 29: +824 (+82..+1,560) vs +1,234 (+196..+2,330); paired -410 (-1,088..+145); total +23,894 vs +35,772; max DD 7,059 vs 10,951.

### WHEN - LIVE H014 signals (expiry / pre-expiry days): SELL 1-ITM opposite minus BUY 1-ITM, Rs per trade (paired)

| Split | Bucket | n | sell - buy (CI) | buy Rs/trade | sell Rs/trade | spread - buy |
|---|---|---|---|---|---|---|
| days to expiry | expiry day | 13 | -755 (-2,225..+546) | +1,848 | +1,093 | -1,398 |
| days to expiry | 1 day | 14 | -421 (-805..-92) | +300 | -121 | -418 |
| days to expiry | 2+ days | 2 | -934 (-1,026..-842) | +3,776 | +2,842 | -2,687 |
| VIX at entry | low VIX | 10 | -635 (-1,463..+97) | +2,125 | +1,489 | -1,672 |
| VIX at entry | mid VIX | 9 | -1,489 (-3,377..-116) | +2,126 | +637 | -2,022 |
| VIX at entry | high VIX | 10 | +219 (-348..+985) | -461 | -242 | +552 |
| index move after entry (afterwards) | against | 10 | +1 (-9..+12) | -1,269 | -1,268 | +232 |
| index move after entry (afterwards) | 0-0.3% with | 5 | +837 (+16..+2,311) | -833 | +5 | +820 |
| index move after entry (afterwards) | >0.3% with | 14 | -1,555 (-2,820..-541) | +3,759 | +2,204 | -2,559 |

### ALL-DAYS trend signals

| Signal side | Structure | n | Rs/trade (5..95% CI) | total | win % | max DD | worst | avg premium (+credit/-debit) | margin | minus BUY leg, paired (CI) | 2019-22 / 2023-26 diff | stress diff | no-cap Rs/trade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BEARISH | BUY 1-ITM (live) | 58 | +588 (-26..+1,306) | +34,088 | 36 | 8,511 | -1,264 | -10,231 | premium only | - | - | - | +490 |
| BEARISH | SELL 1-ITM opposite | 58 | +382 (-98..+928) | +22,136 | 40 | 6,894 | -1,343 | +10,359 | ~Rs 1-1.5 lakh (est.) | -206 (-551..+71) | -156 / -336 | -335 | +102 |
| BEARISH | SELL ATM opposite | 58 | +188 (-247..+686) | +10,921 | 40 | 9,844 | -1,264 | +8,534 | ~Rs 1-1.5 lakh (est.) | -399 (-842..-45) | -359 / -506 | -378 | +8 |
| BEARISH | credit spread (sell ATM, buy 4 strikes out) | 58 | -176 (-404..+59) | -10,222 | 40 | 15,894 | -1,264 | +4,566 | ~max loss (est.) | -764 (-1,355..-268) | -826 / -602 | -922 | -95 |
| BULLISH | BUY 1-ITM (live) | 35 | +954 (+179..+1,794) | +33,400 | 49 | 8,845 | -1,319 | -9,969 | premium only | - | - | - | +954 |
| BULLISH | SELL 1-ITM opposite | 35 | +635 (-15..+1,342) | +22,218 | 49 | 7,581 | -1,264 | +9,888 | ~Rs 1-1.5 lakh (est.) | -319 (-589..-56) | -385 / -194 | -270 | +780 |
| BULLISH | SELL ATM opposite | 35 | +440 (-119..+1,044) | +15,403 | 49 | 6,900 | -1,264 | +8,287 | ~Rs 1-1.5 lakh (est.) | -514 (-870..-189) | -566 / -416 | -408 | +700 |
| BULLISH | credit spread (sell ATM, buy 4 strikes out) | 35 | +105 (-245..+483) | +3,663 | 54 | 6,575 | -1,264 | +3,722 | ~max loss (est.) | -850 (-1,457..-295) | -646 / -1,239 | -819 | +121 |

Owner's book (BUY CE on bullish + SELL CE on bearish) vs live book (buy CE / buy PE), n = 93: +597 (+170..+1,054) vs +726 (+236..+1,260); paired -129 (-336..+45); total +55,536 vs +67,488; max DD 6,500 vs 6,707.

### WHEN - ALL-DAYS trend signals: SELL 1-ITM opposite minus BUY 1-ITM, Rs per trade (paired)

| Split | Bucket | n | sell - buy (CI) | buy Rs/trade | sell Rs/trade | spread - buy |
|---|---|---|---|---|---|---|
| days to expiry | expiry day | 13 | -755 (-2,225..+546) | +1,848 | +1,093 | -1,398 |
| days to expiry | 1 day | 14 | -421 (-805..-92) | +300 | -121 | -418 |
| days to expiry | 2+ days | 66 | -113 (-230..-6) | +595 | +482 | -758 |
| VIX at entry | low VIX | 31 | -85 (-382..+174) | +711 | +627 | -616 |
| VIX at entry | mid VIX | 31 | -458 (-1,053..-81) | +878 | +420 | -973 |
| VIX at entry | high VIX | 31 | -203 (-530..+131) | +587 | +384 | -800 |
| index move after entry (afterwards) | against | 37 | -5 (-21..+10) | -1,185 | -1,190 | +205 |
| index move after entry (afterwards) | 0-0.3% with | 20 | +345 (+63..+717) | -134 | +211 | +114 |
| index move after entry (afterwards) | >0.3% with | 36 | -829 (-1,360..-369) | +3,167 | +2,338 | -2,331 |

### CONTROL: coin-flip direction every day

| Signal side | Structure | n | Rs/trade (5..95% CI) | total | win % | max DD | worst | avg premium (+credit/-debit) | margin | minus BUY leg, paired (CI) | 2019-22 / 2023-26 diff | stress diff | no-cap Rs/trade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BEARISH | BUY 1-ITM (live) | 917 | -81 (-176..+18) | -74,060 | 23 | 98,280 | -1,714 | -6,799 | premium only | - | - | - | -51 |
| BEARISH | SELL 1-ITM opposite | 917 | -177 (-253..-98) | -162,731 | 23 | 163,618 | -2,542 | +7,429 | ~Rs 1-1.5 lakh (est.) | -97 (-136..-59) | -114 / -79 | -104 | -224 |
| BEARISH | SELL ATM opposite | 917 | -151 (-215..-83) | -138,296 | 25 | 138,296 | -1,856 | +5,599 | ~Rs 1-1.5 lakh (est.) | -70 (-122..-20) | -120 / -19 | -59 | -191 |
| BEARISH | credit spread (sell ATM, buy 4 strikes out) | 917 | -233 (-272..-191) | -213,445 | 25 | 213,445 | -1,877 | +3,687 | ~max loss (est.) | -152 (-224..-84) | -219 / -83 | -194 | -264 |
| BULLISH | BUY 1-ITM (live) | 862 | -80 (-181..+20) | -69,249 | 25 | 95,491 | -1,363 | -7,581 | premium only | - | - | - | -89 |
| BULLISH | SELL 1-ITM opposite | 862 | -169 (-245..-92) | -145,336 | 27 | 162,886 | -1,773 | +6,716 | ~Rs 1-1.5 lakh (est.) | -88 (-130..-47) | -91 / -86 | -60 | -198 |
| BULLISH | SELL ATM opposite | 862 | -159 (-221..-95) | -136,799 | 28 | 152,246 | -1,367 | +5,128 | ~Rs 1-1.5 lakh (est.) | -78 (-136..-25) | -91 / -67 | -38 | -164 |
| BULLISH | credit spread (sell ATM, buy 4 strikes out) | 862 | -235 (-275..-194) | -202,261 | 27 | 208,684 | -1,347 | +3,060 | ~max loss (est.) | -154 (-227..-82) | -166 / -143 | -167 | -236 |

Owner's book (BUY CE on bullish + SELL CE on bearish) vs live book (buy CE / buy PE), n = 1779: -130 (-194..-64) vs -81 (-150..-8); paired -50 (-71..-31); total -231,980 vs -143,309; max DD 244,966 vs 173,417.

### WHEN - CONTROL: coin-flip direction every day: SELL 1-ITM opposite minus BUY 1-ITM, Rs per trade (paired)

| Split | Bucket | n | sell - buy (CI) | buy Rs/trade | sell Rs/trade | spread - buy |
|---|---|---|---|---|---|---|
| days to expiry | expiry day | 328 | -140 (-272..-21) | -94 | -233 | -126 |
| days to expiry | 1 day | 312 | -92 (-148..-40) | -128 | -220 | -127 |
| days to expiry | 2+ days | 1139 | -79 (-102..-57) | -64 | -143 | -168 |
| VIX at entry | low VIX | 595 | -64 (-111..-21) | -127 | -190 | -90 |
| VIX at entry | mid VIX | 590 | -110 (-162..-62) | -56 | -165 | -164 |
| VIX at entry | high VIX | 593 | -104 (-160..-50) | -59 | -163 | -206 |
| index move after entry (afterwards) | against | 923 | +7 (-0..+14) | -862 | -856 | +241 |
| index move after entry (afterwards) | 0-0.3% with | 559 | +75 (+45..+106) | -65 | +9 | +15 |
| index move after entry (afterwards) | >0.3% with | 297 | -717 (-867..-576) | +2,321 | +1,604 | -1,694 |
