---
templates: [manila]
---

#>
> header_fields: {"Mission": "Apollo 13", "Date": "13.04.1970", "CSM": "109", "Report": "15.06.1970"}
> footer_fields: ["Apollo 13 Review Board", "Oxygen tank no. 2", "E. M. Cortright, chairman"]
> stamp: CSM-109
> cover: True
> title: Apollo 13 oxygen tank failure
> subtitle: The accident of 13 April 1970 and the findings of the Cortright board
> author: ["Space Systems Engineering, lecture 11", "Notes by D. Hartwell"]
> date: 15.06.1970

# Accident in three figures

> cell grid : [["time"], ["link"], ["power"]], labels={"time": "Time", "link": "Telemetry", "power": "Ground power"}, anchors={"time": "center-left", "link": "center-left", "power": "center-left"}
> add key figure : "55:54", "Ground elapsed time", "03:08 UTC on 14 April 1970.", region="time"
> add key figure : "1.8 s", "Signal lost", "Antenna fell back to wide beam.", region="link"
> add key figure : "65 V", "On the tank switches", "They were made for 28 V.", region="power"

# Mission and crew
## Seventh crewed Apollo mission, third planned Moon landing

> cell grid : [["crew", "vehicle", "happened"], ["crew", "plan", "return"]], width_ratios=[1, 1.6, 1.6], labels={"crew": "Crew", "vehicle": "Vehicle", "happened": "Happened", "plan": "Plan", "return": "Return"}

> region : "crew"

**J. A. Lovell**

J. L. Swigert

F. W. Haise

> region : "vehicle"

Saturn V SA-508 with CSM-109 *Odyssey* and LM-7 *Aquarius*.

> region : "happened"

An oxygen tank in the service module failed two days into the flight.

> region : "plan"

A landing at Fra Mauro, reached on a hybrid trajectory.

> region : "return"

Around the Moon with the LM as lifeboat, to the South Pacific.

#>
> section: Flight

# From the television broadcast to the venting of oxygen, in ground elapsed time, with the calls from the spacecraft as transmitted

- **55:00:00** Television broadcast from *Odyssey* and *Aquarius*.
- **55:53:18** Swigert switches on the tank fans.
- **55:54:53** A "pretty large bang"; telemetry lost for 1.8 seconds.

> pause

- **55:55:19** Swigert: "Okay, Houston, we've had a problem here."
- **55:55:42** Lovell: "We've had a Main B Bus undervolt."
  - Two of the three fuel cells are found dead.
  - Lovell sees "a gas of some sort" venting into space.

# Burns made with the lunar module

> region : "content", anchor="center"
> add image : "figures/lm_burns.png", width="70%"

#>
> section: Inquiry

# History of oxygen tank no. 2

| Date | Place | Event |
|:--|:--|:--|
| 1962 | Beech | Switches specified for 28 V |
| 1965 | Beech | Specification raised to 65 V |
| 11.1968 | Downey | Shelf dropped 2 in; refitted to SM-109 |
| 16.03.1970 | KSC | Tank will not drain after the test |
| 27.03.1970 | KSC | Heaters used to boil off the oxygen |

The switches Beech had fitted were never rated for 65 V.

# Detanking with the heaters

> cell grid : [["chart", "notes"]], width_ratios=[1.5, 1], labels={"chart": "Temperature, deg F", "notes": "Reading"}
> add bar chart : {"Switch": 80, "Gauge": 85, "Heater": 1000}, region="chart", height=4.3, highlight="Heater"
> region : "notes"

The switches were to open at 80 F and failed under 65 V.

The gauge read no higher than 85 F. The heater tube may have reached 1,000 F, damaging the Teflon insulation.

# Findings of the board

- The failure began in oxygen tank no. 2 of the service module.
- Damaged Teflon insulation let the fan wires short and ignite.
- Pressure rose until the tank dome failed.
- The Sector 4 panel blew out and hit the high-gain antenna.
- Shock closed the oxygen valves of fuel cells 1 and 3.

# Changes for Apollo 14

- [x] Thermostats upgraded to handle the proper voltage
- [x] Stirring fans removed from the oxygen tanks
- [x] Third oxygen tank added, with an isolation valve
- [x] Wiring in Bay 4 sheathed in stainless steel
- [x] Emergency water and battery carried
- [ ] Tank heaters removed (kept: they hold the pressure)

# From the report

> region : "content", anchor="center-left"

"The imperfection in Apollo 13 constituted a near disaster, averted only by outstanding performance on the part of the crew and the ground control team which supported them."

> add stamp : "Final report", pos=(3.9, -2.2)
