# SIMs, carriers and the limits a Linux phone runs into (research 2026-12-16)

Bryson 2026-12-16: "Do research across all Linux SIM services", "make sure we understand the limitations that we're
pushing up against". Sources at the end; most carrier evidence is community reports (2020-2026), not carrier policy.

## The limits, in the order a call hits them
1. **The carrier must let the phone on (IMEI approval).** AT&T and Verizon (and their MVNOs: Cricket, Visible, ...)
   check the phone's IMEI against approved-device lists and refuse or cripple unapproved phones; Librem 5 and
   PinePhone owners hit this on both. Moving a SIM from an approved phone to an unapproved one can be noticed later.
   T-Mobile and its MVNOs are the lenient ones: they may say "not compatible" yet still work.
   **Our Duo, 12-16:** the Visible (Verizon) SIM was refused, cause "gprs-and-non-gprs-not-allowed" (EMM cause 7), with
   Verizon's other PLMNs marked forbidden. CONFIRMED 12-16: Visible's IMEI check says "Your phone isn't compatible
   with our network, Device: MICROSOFT SURFACE DUO 2". Verizon and its MVNOs are out for the Duo 2.
2. **Calls need VoLTE.** US 3G is gone and 2G is mostly gone, so a call is VoLTE or nothing. The modem's IMS stack has
   to register, using the modem's own carrier profile (MBN); OpenDuo's 2026-12-15 preview added this (81voltd) but was
   tested on one operator only. Every new carrier is a fresh test (T-Mobile, AT&T, Verizon all differ).
3. **Call audio lives in the DSP, not Linux (Qualcomm).** Mic -> DSP -> modem; Linux never sees the samples, so an
   app cannot play into or record a call. Doorman's kernel work (docs/kernel-incall.md) adds in-call music / record;
   until it is upstream, each phone needs the patched kernel + 3 device-tree links.
4. **Keypresses (DTMF) from the caller** must be reported by the modem (ModemManager DtmfReceived, 1.24+); modem
   dependent, untested on the Duo.
5. **Things nobody tests:** emergency calls (no one dials 911 to test), roaming, airplane mode, second SIM / eSIM
   slot switching (the Duo's QMI slot switch failed with "Internal" on 12-16).
6. **Not a cell problem:** Google Voice has no answering API (forward it to the cell or a SIP line); Google Fi MMS is
   non-standard and fails on Linux phones.

## Options, best first for a Linux phone in the US
| Service | Network | Linux phone reports | Notes |
|---|---|---|---|
| Mint Mobile | T-Mobile | calls, SMS, MMS, data work (PINE64 wiki) | cheap prepaid; best first test SIM |
| Tello | T-Mobile | all four work (PINE64 wiki, DanctNIX/Phosh) | pay-as-you-go |
| US Mobile "Light Speed" | T-Mobile | worked on postmarketOS | its Verizon "Warp" SIM did NOT |
| Google Fi | T-Mobile only | calls, SMS, data; MMS broken | non-standard MMS |
| Purism AweSIM / SIMple | US GSM | made for the Librem 5 | about $39-169/mo; check puri.sm |
| AT&T, Cricket | AT&T | IMEI whitelist blocks unapproved phones | avoid for unapproved devices |
| Verizon, Visible | Verizon | Librem 5 blocked; our Duo refused | avoid unless the IMEI is approved |
| JMP.chat | VoIP (XMPP + SIP) | real US/CA number on any Linux phone | no carrier limits; SIP calls (minute caps reported) |
| SIP (voip.ms etc.) | VoIP | Doorman's SIP line works today | forward Google Voice / any number to it |

## What this means for Doorman
- Test SIM for the Duo: a T-Mobile MVNO prepaid (Mint or Tello), not Visible/AT&T.
- The product claim is "Doorman on any Linux phone where calls already work"; the SIP line is the
  carrier-independent path, the cell line follows the phone's VoLTE + call-audio status.

Sources: PINE64 wiki "PinePhone Carrier Support" (wiki.pine64.org/wiki/PinePhone_Carrier_Support); Purism forums
"Librem 5 Blocked on Verizon", "AT&T Troubleshooting"; PINE64 forum "US cellular service"; puri.sm Librem AweSIM;
jmp.chat FAQ; computingforgeeks "Best Linux Phone 2026"; MIT IAP 2026 mobile Linux handout.
