# Extras

Orpheus has eight optional changes built in. There is nothing to install.

**All of them are off until you turn them on.** With everything off, this is the original game. Turn them on in **CONFIG → EXTRAS** (on the title screen or in the camp menu), or in `orpheus.ini`:

```ini
[extras]
direct_commands = 1
quick_travel = 1
choose_skills = 1
equip_all = 1
never_tired = 1
shared_exp = 1
highest_floor = 1
night_shops = 1
```

They work in The Journey and The Answer, unless a section says otherwise. You can switch any of them on or off at any time. Your save stays an ordinary save: it loads with everything off, in older Orpheus and on a PS2.

## Direct commands (`direct_commands`)

In a fight, the Tactics list has one more entry at its end: **Direct Commands**. A friend set to it gets your command wheel on their turn, and you choose what they do. The other tactics work as before.

- **Turn on Tactics Memory in the game's CONFIG** if the choice should last. Without it the game puts every friend back on Act Freely after each fight, this one too. With it, `orpheus.ini` remembers who is on Direct Commands, once for The Journey and once for The Answer: your other saves start with the same friends on it.
- Attack, Skill, Item and Wait work as on your own turn. Skill shows their own Persona's skills and uses their own HP or SP. Fusion spells stay yours.
- Item opens your bag. On any other tactic a friend only has the few items of their own, as before.
- Escape asks you first. Then only that friend leaves the fight.
- Tactics and Persona are grey: you change tactics on your own turn, and a friend has only one Persona. L1 (analysis) works on their turn too.
- Skills that act at the start of a turn (Regenerate, Invigorate, Spring of Life) work as always.
- While a friend is charmed, enraged or scared, the game plays their turn as before. Rush and Orgia Mode are unchanged.
- Enemies and the camera follow whoever is acting.
- Early in Tartarus, one extra help window explains this.
- With the switch off, or in older Orpheus, such a friend is on Act Freely.

The idea comes from [Direct Commands](https://gamebanana.com/mods/426860) by Alexankitty, teolicht and TGE (original author).

## Quick travel (`quick_travel`)

Press Square in town, at school or in the dorm: a list of the places you can go to right now. Choose one and you are there. On a keyboard Square is V, Start Enter and Select Backspace.

- Up and Down move, Cross goes there, Circle goes back, Square closes the list. Left and Right turn the page.
- Start: the shops and facilities of this area. A shop puts you in front of its door; press Cross to go in.
- Select: the map. Choose an area, then a place in it.
- Only places you could walk to right now are listed. Closed doors, places with a scene waiting and anything that would pass the time are left out. Nothing is skipped and the time does not change.
- Where there are no doors to list (the shrine, the dorm's entrance), the list opens on the map.
- The police station and Be Blue V are not listed at night, even with Night shops on: walk there.
- Not available in Tartarus. In The Answer the list stays empty until you have been into the dungeon once.

The idea comes from [Quick Travel+](https://gamebanana.com/mods/398163) by Primogenitor, RVRZERO, vim, Alexankitty and teolicht, after the original by Tekka.

## Choose skills (`choose_skills`)

At a fusion, you choose the skills the new Persona inherits.

- After you pick the Personas, mark the skills you want in a list. The new Persona changes as you mark.
- You get as many skills as the game would have given, from the same ones it could have given.
- Cross marks and unmarks. Circle takes back the last mark, or goes back if nothing is marked. Left and Right turn the page, L1 and R1 show the Personas being fused.
- There is no list when every skill that can pass on does, or when Igor would refuse the fusion anyway.
- Fusion accidents and Social Link experience work as before.

The idea comes from [Manual Skill Inheritance](https://gamebanana.com/mods/531295) by teolicht and RVRZERO.

## Everyone's gear (`equip_all`)

Change everyone's equipment from the camp menu, including friends who aren't with you.

- Equip shows you first, then every friend on the team. L1 and R1 move between them, Left and Right show the Persona.
- Cross changes a weapon, armor, shoes or an accessory. The usual rules say who can wear what. Fuuka's gear can be seen but not changed.
- Fuuka's "Check everyone's status" opens the same list, and you can change things there too.
- In Tartarus, friends show a new weapon or outfit as soon as you close the menu.

The idea comes from [Enhanced Equipment Management](https://gamebanana.com/mods/458836) by teolicht.

## Never tired (`never_tired`)

Nobody gets tired in Tartarus: not you, not your friends.

- Fighting and climbing no longer wear anyone out.
- A friend who was knocked out still goes home when you return to the entrance, but isn't tired the next night.
- Tiredness and sickness from the story, events and the shrine still happen. Anyone already tired recovers as usual.
- The Answer has no tiredness, so nothing changes there.

The idea comes from [Never tired](https://gamebanana.com/mods/474418) by Sir Toasterpastry.

## Shared EXP (`shared_exp`)

Friends waiting at the entrance get EXP too, as much as if they had fought.

- The Journey: everyone on the team that night, as the camp's party screen shows. Someone who went home, or who the story has away, gets nothing.
- The Answer: the friends Fuuka lists when you ask her to check everyone's status, Metis included. Nothing is shared after the team splits near the end.
- A friend knocked out in the fight gets nothing, as always.
- Your own Personas and Fuuka get EXP as before. Mitsuru gets none while she is your navigator.
- Waiting friends level up and learn skills without any extra screen.

The idea comes from [Share Party Experience](https://gamebanana.com/mods/533989) by teolicht.

## Highest floor (`highest_floor`)

When you take the stairs at the Tartarus entrance, choose 2F or the highest floor you reached. The cursor starts on the highest floor. Circle keeps you at the entrance.

- The list appears once you have been above 2F. It never goes past 262F.
- You have been on that floor before, so nothing below it blocks you. A guardian you haven't beaten is still there.
- The Journey only.

The idea comes from [Return to Highest Floor](https://gamebanana.com/mods/459400) by moddaman.

## Night shops (`night_shops`)

The police station and Be Blue V are also open in the evening.

- On days when the story closes them or something happens there, nothing changes.
- The Journey only.

The idea comes from [Shop Everywhere at Night](https://gamebanana.com/mods/50314) by Tekka.

## Known things

- The Answer: after a change made at Fuuka's "Check everyone's status", Aigis holds her old weapon until you next open the camp menu.
