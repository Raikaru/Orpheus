void kwlnInitPS2Systems()
{
    /* Persona 3 FES port: the IOP bring-up (sceSifInitRpc/InitIopHeap/RebootIop/SyncIop, sceCdInit/sceCdMmode, the 15 LOAD_IOP_MODULE calls)
     * is not run; the host side (settings, audio hooks, the disc mount) is p3_platform_init (src/platform/kernel_init.c). */
    extern void p3_platform_init(void);

    p3_platform_init();

    AddIntcHandler(INTC_TIM0, kwlnT0OverflowHandler, 0);

    sT0Count64 = 0;

    DPUT_T0_COUNT(0);
    DPUT_T0_COMP(0);
    DPUT_T0_HOLD(0);
    DPUT_T0_MODE((1 << T_MODE_CLKS_O) | (1 << T_MODE_CUE_O) | (1 << T_MODE_OVFE_O));
    DPUT_T1_COUNT(0);

    EnableIntc(INTC_TIM0);

    gFrameCount = 0;
    gFrameCount2 = 0;

    H_Pad_Init();
    H_Memcard_Init();

    sMainThreadId = GetThreadId();
}
