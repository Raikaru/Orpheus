# Override worklist (Persona 3)

Izanagi's Persona 4 overrides that are *not* in `overrides/`: parked in `parked/p4/overrides/` with the reason. Regenerate with
`python tools/p3/carry_overrides.py --write` (the carried set is rewritten, the parked list is this file).

309 carried, 377 parked.

| P4 address | P4 name | subsystem | reason |
|---|---|---|---|
| 00100230 | kwlnProbeHeapBudget | kernel:kwln | no identical P3 twin (none) |
| 00100310 | kwlnHandleTimerInterrupt | kernel:kwln | no identical P3 twin (edited) |
| 00100350 | kwlnInitIop | kernel:kwln | no identical P3 twin (near) |
| 00100e30 | kwlnEnableInterrupts | kernel:kwln | no identical P3 twin (near) |
| 00101350 | kwlnMainLoop | kernel:kwln | no identical P3 twin (edited) |
| 00104c50 | datEntryTableUseBuiltin | game:g_data | no identical P3 twin (edited) |
| 00105dc0 | datSetEquippedItemByUnit | game:g_data | no identical P3 twin (edited) |
| 00106600 | datItemCount | game:g_data | no identical P3 twin (edited) |
| 00106620 | datItemSetCount | game:g_data | no identical P3 twin (weak) |
| 001067f0 | datGetItemNameId | game:g_data | no identical P3 twin (norm-exact-ambiguous) |
| 00106c80 | datIdBand | game:g_data | no identical P3 twin (edited) |
| 00106cd0 | datGetEquippedItemByUnit | game:g_data | no identical P3 twin (edited) |
| 00106d40 | datAssignEquippedItem | game:g_data | no identical P3 twin (edited) |
| 0010d480 | datBattleUnitLoadCompleteNoop | game:g_data | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 0010e710 | datSaveRestoreImage | game:g_data | no identical P3 twin (edited) |
| 00110810 | datSetStateTableEntry | game:datCalendar | no identical P3 twin (edited) |
| 00110830 | clndGetMoonPhase | game:datCalendar | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 001113b0 | datInitDefaultGameState | game:datCalendar.c(unplaced) | no identical P3 twin (weak) |
| 001117c0 | initDataReadStep | game:Main/init.c | no identical P3 twin (near) |
| 00116820 | shdPersonaDrawAffinityPanel | game:shdPersona | no identical P3 twin (none) |
| 00124830 | titleSelectMenu | game:Main(unplaced) | no identical P3 twin (none) |
| 0012c510 | cmpMainTaskStep | game:Camp | no identical P3 twin (none) |
| 0012d000 | cmpMainTaskCreate | game:Camp | no identical P3 twin (none) |
| 0012e7c0 | titleCollectFlaggedIds | game:Camp(unplaced) | no identical P3 twin (none) |
| 00131730 | cmpEquipBuildItemList | game:Camp | no identical P3 twin (none) |
| 00170b50 | FldCampTriggerTest | game:Kosaka(unplaced) | no identical P3 twin (none) |
| 00174680 | FldEvent_BeginEncounter | game:Kosaka/Field | no identical P3 twin (none) |
| 001747d0 | FldEvent_TriggerUpdate | game:Kosaka/Field | no identical P3 twin (none) |
| 00182bc0 | FldRainUpdate | game:Yajima | no identical P3 twin (none) |
| 001852f0 | FldNoiseEmitTagged | game:Yajima | no identical P3 twin (none) |
| 00185370 | FldNoiseEmitPlain | game:Graphics | twin 00329550 is claimed by several P4 functions |
| 00192e90 | btlTaskCreate | game:Battle | no identical P3 twin (edited) |
| 001932f0 | btlScriptStartEncounter | game:Battle | no identical P3 twin (edited) |
| 00193840 | btlUnitLoadBlocksFromFile | game:Battle | no identical P3 twin (near) |
| 001a06d0 | btlActionStartInit | game:Battle | no identical P3 twin (none) |
| 001a1c80 | btlActionTargetInit | game:Battle | no identical P3 twin (edited) |
| 001a2b50 | btlActionAiUpdate | game:Battle | no identical P3 twin (near) |
| 001a4800 | btlActionReadyUpdate | game:Battle | no identical P3 twin (edited) |
| 001b15b0 | btlActionUpdateQueue | game:Battle | no identical P3 twin (edited) |
| 001b1d70 | btlMainUnitCreateInit | game:Battle | no identical P3 twin (edited) |
| 001d44a0 | btlFormationVuTransform | game:Battle | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 001d5130 | btlFormationAttachRotation | game:Battle | no identical P3 twin (near) |
| 001e1530 | btlAICommandSideIdQueryMyHp | game:Battle | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 001e1800 | btlAICommandSideIdQueryMyBad | game:Battle | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 001e6d20 | btlEffectScriptPickUnitByKind | game:Battle | no identical P3 twin (near) |
| 001f3010 | btlTargetApplyHpSpChange | game:Battle | no identical P3 twin (edited) |
| 001f39d0 | btlTargetConsumeActionCost | game:Battle | no identical P3 twin (edited) |
| 001f5680 | btlActionGetSlotMsgCode | game:Battle | no identical P3 twin (none) |
| 001f6930 | btlSoundSelectCureableStatuses | game:Battle | no identical P3 twin (edited) |
| 002011c0 | btlUiCreateTask | game:Battle | no identical P3 twin (edited) |
| 00202e70 | btlSelectionReadInput | game:Battle | no identical P3 twin (none) |
| 00207140 | btlSelectionRefreshList | game:Battle | no identical P3 twin (none) |
| 0021e050 | btlXpBaseAward | game:comuTimerSequence.c(unplaced) | no identical P3 twin (none) |
| 0021e110 | btlXpPrepareAwards | game:comuTimerSequence.c(unplaced) | no identical P3 twin (none) |
| 0021e9a0 | btlXpApplyAwards | game:comuTimerSequence.c(unplaced) | no identical P3 twin (none) |
| 00231af0 | datUnitInit | game:Main/Battle | no identical P3 twin (near) |
| 00231f80 | datCalcMaxHp | game:Main/Battle | no identical P3 twin (near) |
| 00232290 | datCalcMaxSp | game:Main/Battle | no identical P3 twin (near) |
| 00232680 | datCalcSetBadStatus | game:Main/Battle | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 00232aa0 | datCalcIsFlaggedPersonaSkill | game:Main/Battle | no identical P3 twin (weak) |
| 00232c70 | datCalcGetBattleStat | game:Main/Battle | no identical P3 twin (near) |
| 00233bc0 | datCalcBuffMultiplier | game:Main/Battle | no identical P3 twin (edited) |
| 00235520 | datCalcSkillAmount | game:Main/Battle | no identical P3 twin (weak) |
| 00238940 | datCalcInflictStatus | game:Main/Battle | no identical P3 twin (none) |
| 0023e6f0 | datCalcResolveSkillHit | game:Main/Battle | no identical P3 twin (none) |
| 002411a0 | datCalcHitResult | game:Main/Battle | no identical P3 twin (weak) |
| 00241bc0 | datCalcSkillAppliesToTarget | game:Main/Battle | no identical P3 twin (near) |
| 00242990 | datCalcResolveSkillId | game:Main/Battle | no identical P3 twin (none) |
| 00243840 | datCalcGetIdRecord | game:Main/Battle | no identical P3 twin (near) |
| 00244110 | datScriptCalcPhysicalDamage | game:Main/Battle | no identical P3 twin (near) |
| 00244540 | datScriptCalcMagicDamage | game:Main/Battle | no identical P3 twin (near) |
| 002447c0 | datCalcFormulaTerms13And1A | game:Main/Battle | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 00244870 | datScriptCalcHitRate | game:Main/Battle | no identical P3 twin (edited) |
| 002449c0 | datCalcFormulaScaledRatio | game:Main/Battle | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 00244ad0 | datCalcFormulaPassCalc15 | game:Main/Battle | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 00244b10 | datCalcFormulaWeightedRatio | game:Main/Battle | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 00244c10 | datCalcFormulaInverseRatio | game:Main/Battle | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 00244cf0 | datScriptCalcPhysicalDamageScaled | game:Main/Battle | no identical P3 twin (near) |
| 00244e20 | datCalcFormulaRatioOfProducts | game:Main/Battle | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 00244f60 | datScriptRunCalc | game:Main/Battle | no identical P3 twin (edited) |
| 00245030 | datScriptCalcFloat | game:Main/Battle | no identical P3 twin (near) |
| 0026c310 | MT_Scene_UpdateCameraResource | sce:mt_sceneFunc | no identical P3 twin (edited) |
| 00276420 | frFontRasterUploadGlyph | game:frFontRaster | no identical P3 twin (near) |
| 0029ad40 | scrOpCallCommand | game:Script | no identical P3 twin (edited) |
| 002b32d0 | fclExpandNameTags | game:Yajima | no identical P3 twin (none) |
| 002bc0e0 | fclMesWindowDrawItemEntry | game:Event | no identical P3 twin (edited) |
| 002bc4b0 | fclMesWindowDrawItemCategory | game:Event | no identical P3 twin (none) |
| 002bdb50 | fclShopCreate | game:Event | no identical P3 twin (none) |
| 002bdea0 | fclClearMoonFlagEntries | game:Event | no identical P3 twin (edited) |
| 002e24a0 | yListCreate | game:Yajima | no identical P3 twin (none) |
| 002e2590 | yListCreateChild | game:Yajima | no identical P3 twin (none) |
| 002e2a10 | yListRebuild | game:Yajima | no identical P3 twin (none) |
| 002e3560 | yListRebuildFor | game:Yajima | no identical P3 twin (none) |
| 002e4090 | yListSlotRefresh | game:Yajima | no identical P3 twin (none) |
| 002e5ae0 | yListIsExcludedId | game:Yajima | no identical P3 twin (none) |
| 002e6280 | yListSlotFillByLevel | game:Yajima | no identical P3 twin (none) |
| 002e71c0 | fclUnlockMoonPhaseItems | game:Kosaka/Field | no identical P3 twin (none) |
| 002e7510 | shopSystemCreate | game:Kosaka/Field | no identical P3 twin (none) |
| 002e7ac0 | fclCombineMenuUpdate | game:Kosaka(unplaced) | no identical P3 twin (none) |
| 002e90d0 | fclCombineMenuRoot | game:Event | no identical P3 twin (none) |
| 002eb270 | fclCombineLayoutTransition | game:Event | no identical P3 twin (none) |
| 002ecfc0 | fclCombineBuildRows | game:Event | no identical P3 twin (none) |
| 002f9c30 | fclCombineFuseSourceRecords | game:Event | no identical P3 twin (none) |
| 00303a20 | fclCombineCheckIds | game:Event | no identical P3 twin (none) |
| 00311d60 | cmmCommunityPassesFlagGate | game:Event(unplaced) | no identical P3 twin (near) |
| 00311e40 | cmmCommunityHasFlagGate | game:Event(unplaced) | no identical P3 twin (edited) |
| 00311ea0 | fclFuseTripleArcana | game:Event | no identical P3 twin (near) |
| 00312220 | fclFuseRecipeLookup | game:Event | no identical P3 twin (near) |
| 00312c60 | fclFuseRollPersona | game:Event | no identical P3 twin (weak) |
| 003130e0 | fclFuseLowestCandidateAtLeast | game:Event | no identical P3 twin (near) |
| 003133b0 | fclFuseLowestCandidateAtMost | game:Event | no identical P3 twin (near) |
| 00313690 | datGetSelectorByte | game:Main/g_data.c | no identical P3 twin (norm-exact-ambiguous) |
| 00313800 | fclCombineMaterialListBuild | game:Main(unplaced) | no identical P3 twin (none) |
| 003139d0 | fclCombineMaterialsHeld | game:Main(unplaced) | no identical P3 twin (weak) |
| 00313a80 | fclCombineSlotOwned | game:Main(unplaced) | no identical P3 twin (none) |
| 00313ae0 | fclCombineItemSlot | game:Main(unplaced) | no identical P3 twin (edited) |
| 00317900 | fclCombineDrawEntryCell | game:Event | no identical P3 twin (none) |
| 00318840 | fclCombineUpdateEntryHighlight | game:Event | no identical P3 twin (none) |
| 00318f30 | fclCombineMarkRow | game:Event | no identical P3 twin (none) |
| 003190d0 | fclCombineRowsBusy | game:Event | no identical P3 twin (none) |
| 00332370 | wshopMaterialTalkShowRequirement | game:Event | no identical P3 twin (none) |
| 0035d0a0 | cmpConfigDraw | game:Camp | no identical P3 twin (none) |
| 0035dfb0 | cmpConfigDrawOnOff | game:Camp | no identical P3 twin (none) |
| 0035e820 | cmpConfigDestroy | game:Camp(unplaced) | no identical P3 twin (near) |
| 0035f0c0 | cmpConfigStepInput | game:Camp(unplaced) | no identical P3 twin (none) |
| 003627b0 | cmpSystemMenuUpdate | game:Camp(unplaced) | no identical P3 twin (none) |
| 0038fb50 | func_0038fb50 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df270 |
| 00390290 | func_00390290 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00390520 | func_00390520 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003901e0 p4only_func_00390210 p4only_func_00390280 p4only_func_00390500 p4only_func_003c1ab0 |
| 00395290 | func_00395290 | rw:unattributed | no identical P3 twin (edited) |
| 003954b0 | func_003954b0 | rw:unattributed | no identical P3 twin (none) |
| 003955a0 | func_003955a0 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003963c0 |
| 00395bd0 | func_00395bd0 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003963c0 |
| 003962e0 | func_003962e0 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 003963c0 | func_003963c0 | rw:unattributed | no identical P3 twin (edited) |
| 00396520 | func_00396520 | rw:unattributed | no identical P3 twin (none) |
| 00396750 | func_00396750 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003954b0 p4only_func_003963b0 p4only_func_003963c0 p4only_func_00396520 |
| 00396a40 | func_00396a40 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 00396e80 | func_00396e80 | rw:unattributed | no identical P3 twin (none) |
| 00397480 | func_00397480 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003954b0 |
| 00397c40 | func_00397c40 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003954b0 |
| 00398350 | func_00398350 | rw:unattributed | names P4 addresses with no P3 twin: p4only_D_00884A90 p4only_func_0039aa30 p4only_iGpffffaa08 p4only_iGpffffaa0c |
| 00398970 | func_00398970 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 00399320 | func_00399320 | rw:unattributed | no identical P3 twin (none) |
| 00399450 | func_00399450 | rw:unattributed | no identical P3 twin (none) |
| 003999a0 | func_003999a0 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003983f0 p4only_func_00399210 p4only_func_00399230 p4only_func_00399250 p4only_func_00399320 p4only_func_00399340 |
| 00399db0 | func_00399db0 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_0039ab10 |
| 0039ab20 | func_0039ab20 | rw:unattributed | no identical P3 twin (none) |
| 0039af40 | func_0039af40 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 0039bbd0 | func_0039bbd0 | rw:unattributed | names P4 addresses with no P3 twin: p4only_D_0064F3C0 p4only_func_003d3120 |
| 003a2290 | rpPTankAtomicRenderCB | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003a8840 |
| 003a6ba0 | func_003a6ba0 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003a6650 |
| 003a7f80 | func_003a7f80 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003a7a30 |
| 003a8840 | func_003a8840 | rw:unattributed | no identical P3 twin (near) |
| 003a93b0 | func_003a93b0 | rw:unattributed | no identical P3 twin (near) |
| 003a9f40 | func_003a9f40 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003a93b0 p4only_func_003a9880 |
| 003b4020 | rpPTankSkyInsUV2C | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003b6540 |
| 003b4120 | func_003b4120 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003b6540 |
| 003b4230 | func_003b4230 | rw:unattributed | no identical P3 twin (none) |
| 003b4ab0 | func_003b4ab0 | rw:unattributed | no identical P3 twin (none) |
| 003b4c10 | func_003b4c10 | rw:unattributed | no identical P3 twin (none) |
| 003b4db0 | func_003b4db0 | rw:unattributed | no identical P3 twin (edited) |
| 003b4ff0 | func_003b4ff0 | rw:unattributed | no identical P3 twin (none) |
| 003b5160 | rpPTankGENInsPosNCPSPR | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003b4db0 |
| 003b53b0 | func_003b53b0 | rw:unattributed | no identical P3 twin (edited) |
| 003b5650 | func_003b5650 | rw:unattributed | no identical P3 twin (none) |
| 003b5820 | func_003b5820 | rw:unattributed | no identical P3 twin (edited) |
| 003b5ac0 | func_003b5ac0 | rw:unattributed | no identical P3 twin (none) |
| 003b5bf0 | func_003b5bf0 | rw:unattributed | no identical P3 twin (none) |
| 003b5d20 | func_003b5d20 | rw:unattributed | no identical P3 twin (none) |
| 003b5fb0 | func_003b5fb0 | rw:unattributed | no identical P3 twin (none) |
| 003b6020 | func_003b6020 | rw:unattributed | no identical P3 twin (none) |
| 003b61e0 | func_003b61e0 | rw:unattributed | no identical P3 twin (none) |
| 003b6390 | func_003b6390 | rw:unattributed | no identical P3 twin (none) |
| 003b6420 | func_003b6420 | rw:unattributed | no identical P3 twin (none) |
| 003b64c0 | func_003b64c0 | rw:unattributed | no identical P3 twin (none) |
| 003b6540 | func_003b6540 | rw:unattributed | no identical P3 twin (none) |
| 003b65d0 | func_003b65d0 | rw:unattributed | no identical P3 twin (none) |
| 003b6f00 | RpRandomSeed | rw:unattributed | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 003b7060 | RpRandom | rw:unattributed | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 003b71b0 | _rpSkinSplitDataStreamWrite | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 003b7ca0 | func_003b7ca0 | rw:rpskin | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 003b8930 | func_003b8930 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 003b8e50 | func_003b8e50 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003b90b0 | func_003b90b0 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003bbf80 | func_003bbf80 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 003bc400 | func_003bc400 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 003bc880 | func_003bc880 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 003bd160 | func_003bd160 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003bbe60 p4only_func_003bbe80 p4only_func_003bcbc0 p4only_func_003e9eb0 |
| 003be180 | func_003be180 | rw:unattributed | no identical P3 twin (near) |
| 003bebb0 | func_003bebb0 | rw:unattributed | no identical P3 twin (none) |
| 003bfae0 | func_003bfae0 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003bfd00 | func_003bfd00 | rw:unattributed | retail-address literals not retargeted: 0x003bfdec |
| 003c0700 | func_003c0700 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003c0880 p4only_func_003c08c0 |
| 003c0960 | func_003c0960 | rw:unattributed | no identical P3 twin (none) |
| 003c6080 | func_003c6080 | rw:unattributed | no identical P3 twin (near) |
| 003c8200 | func_003c8200 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003c6080 |
| 003c8920 | func_003c8920 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003c6080 |
| 003c9940 | func_003c9940 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003be180 |
| 003ca740 | func_003ca740 | rw:unattributed | no identical P3 twin (none) |
| 003ce2e0 | func_003ce2e0 | rw:unattributed | no identical P3 twin (none) |
| 003d0790 | func_003d0790 | rw:unattributed | no identical P3 twin (none) |
| 003d2010 | func_003d2010 | rw:unattributed | retail-address literals not retargeted: 0x00763BBC |
| 003d3130 | func_003d3130 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003d3780 | func_003d3780 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003d5600 | func_003d5600 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 003d59d0 | func_003d59d0 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003d5bc0 | func_003d5bc0 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003d6350 | func_003d6350 | rw:rtanim | retail-address literals not retargeted: 0x003d63e4 |
| 003d6790 | func_003d6790 | rw:rtanim | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 003d68b0 | func_003d68b0 | rw:rpuvanim | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003d6fb0 | func_003d6fb0 | rw:rpuvanim | names P4 addresses with no P3 twin: p4only_func_0044b950 |
| 003d75b0 | func_003d75b0 | rw:rpuvanim | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 003d7a20 | func_003d7a20 | rw:rpuvanim | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003d7ac0 | func_003d7ac0 | rw:rpuvanim | names P4 addresses with no P3 twin: p4only_func_003df240 |
| 003d81d0 | func_003d81d0 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 p4only_func_003df270 |
| 003d8300 | func_003d8300 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 p4only_func_003df270 |
| 003dc490 | sqrtf | rw:unattributed | no identical P3 twin (none) |
| 003dc610 | RtQuatConvertFromMatrix | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003dc490 |
| 003de2d0 | func_003de2d0 | rw:unattributed | no identical P3 twin (near) |
| 003de740 | func_003de740 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_004270f8 |
| 003dea20 | func_003dea20 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003dd590 p4only_func_003de2d0 p4only_func_003de2f0 p4only_func_003de9b0 p4only_func_003dea10 p4only_iGpffffba38 |
| 003e05f0 | RwMatrixMultiply | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003e22c0 | func_003e22c0 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003f0610 | AllocateToLeaf | rw:imrascnv | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003f07d0 | func_003f07d0 | rw:palquant | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003f1ce0 | func_003f1ce0 | rw:palquant | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003f24a0 | func_003f24a0 | rw:palquant | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 003f26c0 | func_003f26c0 | rw:palquant | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0040fcd0 | RpSkyTexCacheRasterLock | rw:texcache | no identical P3 twin (near) |
| 00410420 | RwIm3DTransform | rw:baim3d | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004104d0 | RwIm3DEnd | rw:baim3d | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00410520 | RwIm3DRenderIndexedPrimitive | rw:baim3d | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004106a0 | RwIm3DRenderPrimitive | rw:baim3d | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00410800 | RwIm3DRenderTriangle | rw:baim3d | no identical P3 twin (none) |
| 00410930 | RwIm3DRenderLine | rw:baim3d | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004125e0 | func_004125e0 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00412ca0 | func_00412ca0 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004143f0 | func_004143f0 | rw:unattributed | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00415ad0 | func_00415ad0 | rw:unattributed | no identical P3 twin (none) |
| 00416cf0 | func_00416cf0 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_003df240 p4only_func_003df270 |
| 00416df0 | func_00416df0 | rw:unattributed | no identical P3 twin (none) |
| 00416e10 | func_00416e10 | rw:unattributed | no identical P3 twin (edited) |
| 00417310 | func_00417310 | rw:unattributed | no identical P3 twin (none) |
| 00417470 | func_00417470 | rw:unattributed | names P4 addresses with no P3 twin: p4only_func_00415ad0 p4only_func_00416df0 p4only_func_00416e10 p4only_func_00417310 |
| 00418b18 | func_00418b18 | sce/libc:unattributed | names P4 addresses with no P3 twin: p4only_func_004214c0 |
| 0043a978 | func_0043a978 | sce/libc:unattributed | no identical P3 twin (near) |
| 00450dd0 | sdkDbprtPrint | game:sdkDbprt | no identical P3 twin (none) |
| 00450e80 | sdkDbprtPrintColor | game:sdkDbprt | no identical P3 twin (none) |
| 00455230 | H_Cdvd_SelectDirectory | platform:h_cdvd | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00456150 | H_Cdvd_ReadSync | platform:h_cdvd | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004561a0 | H_Cdvd_StartPlayback | platform:h_cdvd | names P4 addresses with no P3 twin: p4only_func_0050c008 |
| 00460a80 | PrimClearNodes | game:Graphics | no identical P3 twin (edited) |
| 00463930 | tmxDecodeStream | kernel:sdkUttmx | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 00463ea0 | tmxDmaCopy | kernel:sdkUttmx | no identical P3 twin (near) |
| 00464650 | H_Memcard_BeginLoad | kernel:h_memcard | twin 0018f170 is claimed by several P4 functions |
| 00465570 | H_Memcard_BeginSave | kernel:h_memcard | twin 0018f170 is claimed by several P4 functions |
| 0047b0c0 | mdlReadAuxChunks | game:Graphics | no identical P3 twin (edited) |
| 00484b30 | write | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00484bb0 | mdlEffectBuildFromResource | game:Graphics | no identical P3 twin (edited) |
| 00485630 | mdlEffectCommitTreeFrame | game:Graphics | no identical P3 twin (near) |
| 00485870 | mdlEffectFlushTreeFrame | game:Graphics | no identical P3 twin (near) |
| 00485c80 | mdlEffectCloneWithNodes | game:Graphics | no identical P3 twin (edited) |
| 004861f0 | mdlEffectSetChildPositions | game:Graphics | no identical P3 twin (near) |
| 00486330 | mdlEffectSetChildRotations | game:Graphics | no identical P3 twin (near) |
| 00486400 | mdlEffectSetChildScales | game:Graphics | no identical P3 twin (near) |
| 004865c0 | mdlEffectApplyPackedColor | game:Graphics | no identical P3 twin (near) |
| 00486840 | mdlEffectResolveChildOffset | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00486970 | mdlEffectResolveChildOrientation | game:Graphics | names P4 addresses with no P3 twin: p4only_func_0044b950 |
| 00487c30 | ParticleUpdateScaled | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00487fb0 | ParticleProjectVertices | game:Graphics | no identical P3 twin (near) |
| 00488d70 | ParticleDrawBillboards | game:Graphics | no identical P3 twin (near) |
| 0048a000 | mdlEffectEmitTagPair | game:Graphics | twin 00329550 is claimed by several P4 functions |
| 0048a150 | mdlEffectBuildBasisRows | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048a2b0 | mdlEffectAimDirection | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048a460 | mdlEffectProjectAnchorDepth | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048a510 | mdlEffectAnchorOnScreen | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048a650 | mdlEffectAnchorScreenScale | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048a810 | mdlEffectCatmullRomVU | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048a980 | effMiscMatrixToQuatVU | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048abd0 | mdlEffectSamplePackedColor | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048b220 | mdlEffectSampleKeyState | game:Graphics | names P4 addresses with no P3 twin: p4only_func_0044b950 |
| 0048b340 | mdlEffectUpdateParticleTrail | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048c4e0 | EffMotionEmitterUpdate | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048cdf0 | mdlEffectUpdateHelixEmitter | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048d8c0 | mdlEffectUpdateOrbitEmitter | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048e2f0 | EffConeEmitterUpdate | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048ec50 | EffConeAngleEmitterUpdate | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0048f5f0 | EffBezierEmitterUpdate | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004903c0 | mdlEffectUpdateFloorEmitter | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00490c40 | mdlEffectUpdateBoundedEmitter | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00492b20 | mdlEffectAllocateTrackPath | game:Graphics | no identical P3 twin (edited) |
| 004938e0 | TrackUpdateSlots | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004941f0 | mdlEffectInterpolateRibbonColors | game:Graphics | no identical P3 twin (near) |
| 00494740 | mdlEffectAdvanceRibbon | game:Graphics | names P4 addresses with no P3 twin: p4only_fGpffff80c0 |
| 004956b0 | ThunderBoltUpdateStrip | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00495f80 | ThunderBoltWriteRows | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004968a0 | ThunderOrbitBoltUpdateStrip | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00497460 | ThunderOrbitBoltWriteRows | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00497ce0 | ThunderPairedUpdateStrip | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00498650 | ThunderPairedWriteRows | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004988c0 | ThunderTextureForIndex | game:Graphics | no identical P3 twin (edited) |
| 00498f10 | RingRebuildCircle | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004992a0 | RingUpdateRowColour | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00499730 | RingRebuildStrip | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00499a30 | RingUpdateLineSegment | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 00499e40 | RingRebuildCircleScaled | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049a1a0 | RingUpdateRowColourAlt | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049a370 | RingCreateKindInstance | game:Graphics | no identical P3 twin (edited) |
| 0049aa30 | FlashRotatingEmitQuads | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049b2b0 | FlashRotatingPackColors | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049b690 | FlashRadialEmitQuads | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049bff0 | FlashRadialPackColors | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049c3d0 | FlashEvolvingRadialEmitQuads | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049cd10 | FlashEvolvingRadialPackColors | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049d360 | FlashEvolvingRadialEmitDirectionalQuads | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049db20 | FlashTexturedPackColors | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049e150 | FlashTexturedEmitDirectionalQuads | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049e920 | FlashCenteredStripPackColors | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049ef50 | FlashCenteredStripEmitQuads | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049f820 | FlashBoxPackColors | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 0049fbf0 | FlashBoxEmitQuads | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004a05f0 | FlashAgedBoxPackColors | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004a0c00 | FlashAgedBoxEmitQuads | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004a14a0 | FlashQuadCopyPackColors | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004a1660 | FlashQuadCopyAlloc | game:Graphics | no identical P3 twin (edited) |
| 004a2310 | FunnelWindUpdateStrip | game:Graphics | no identical P3 twin (near) |
| 004a2c90 | FunnelWindPackColors | game:Graphics | no identical P3 twin (near) |
| 004a3640 | FallingFunnelWindUpdateStrip | game:Graphics | no identical P3 twin (near) |
| 004a4000 | FallingFunnelWindPackColors | game:Graphics | no identical P3 twin (near) |
| 004a4a10 | SpiralWindUpdateStrip | game:Graphics | no identical P3 twin (near) |
| 004a52b0 | SpiralWindPackColors | game:Graphics | no identical P3 twin (near) |
| 004a5630 | WindAllocKindEntry | game:Graphics | no identical P3 twin (edited) |
| 004a5bb0 | mdlEffectCreateInstance | game:Graphics | no identical P3 twin (edited) |
| 004a5fc0 | EffSpriteUpdate | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004a6c00 | mdlEffectCreateGridForRecord | game:Graphics | no identical P3 twin (near) |
| 004a6e70 | mdlEffectRenderFlares | game:Graphics | no identical P3 twin (near) |
| 004a93d0 | effBlurFilterUpdateScreenRect | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004a9690 | effBlurFilterUpdateRectFromScale | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004a9bd0 | effBlurFilterStepSlotsA | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004a9fd0 | effBlurFilterStepSlotsC | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004aa2b0 | effBlurFilterUpdateScreenRectSimple | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004aa690 | effBlurFilterStepSlotsB | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004aa960 | effBlurFilterUpdateScreenRectFlagged | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004aab50 | effBlurFilterUpdateRectFromScaleAux | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004aaee0 | effBlurFilterCopiedCreate | game:Graphics | no identical P3 twin (edited) |
| 004ab420 | effBlurFilterDirectCreate | game:Graphics | no identical P3 twin (edited) |
| 004abe80 | EffModelCreate | game:Graphics | no identical P3 twin (edited) |
| 004ac300 | EffModelUpdate | game:Graphics | no identical P3 twin (edited) |
| 004ad030 | EffModelDrawableUpdate | game:Graphics | no identical P3 twin (none) |
| 004ad460 | EffHelperCreate | game:Graphics | no identical P3 twin (edited) |
| 004adb50 | mdlEffectUpdateModelChildTransforms | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004ae0a0 | mdlEffectInitDirectionEntry | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004ae2f0 | mdlEffectMultiplyPaletteColorVU | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004aed70 | ObjectParticleDraw | game:Graphics | no identical P3 twin (near) |
| 004afe20 | DistortParticleDrawSky | game:Graphics | no identical P3 twin (near) |
| 004b0ce0 | DistortParticleProjectRecords | game:Graphics | no identical P3 twin (edited) |
| 004b1290 | mdlEffectSetEulerRotation | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004b12e0 | mdlEffectSetMatrixPose | game:Graphics(unplaced) | names P4 addresses with no P3 twin: p4only_func_004861f0 p4only_func_00486330 |
| 004b1ad0 | mdlEffectUpdateScreenSprite | game:Graphics | no identical P3 twin (near) |
| 004b36b0 | LineNovaUpdateCameraQuads | game:Graphics | no identical P3 twin (near) |
| 004b4430 | LineNovaUpdateVertices | game:Graphics | no identical P3 twin (none) |
| 004b4cb0 | LineNovaCreateKindInstance | game:Graphics | no identical P3 twin (edited) |
| 004b50f0 | EffBattleAllocWork | game:Graphics | no identical P3 twin (edited) |
| 004b55a0 | mdlEffectInstanceAdvance | game:Graphics | no identical P3 twin (edited) |
| 004b5620 | mdlEffectInstanceUpdate | game:Graphics | no identical P3 twin (none) |
| 004bd230 | effMiscAxisAngleMatrix | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004bd380 | effMiscAxisAngleVU | game:Graphics | carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv) |
| 004f13c0 | func_004f13c0 | game:sce | names P4 addresses with no P3 twin: p4only_func_004e2108 |
| 004f1460 | func_004f1460 | game:sce | no identical P3 twin (edited) |
| 004f14e0 | func_004f14e0 | game:sce | no identical P3 twin (edited) |
| 004f53c0 | func_004f53c0 | sce:rofs_mai | product hook (mods/Golden/battle sim/lockstep): not part of the base port |
| 004f9638 | func_004f9638 | game:cri | no identical P3 twin (none) |
| 004f96a0 | func_004f96a0 | game:cri | no identical P3 twin (none) |
| 004f9770 | func_004f9770 | game:cri | no identical P3 twin (none) |
| 004f98a8 | func_004f98a8 | game:cri | no identical P3 twin (none) |
| 004f9910 | func_004f9910 | game:cri | no identical P3 twin (none) |
