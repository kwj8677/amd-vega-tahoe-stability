// X512DA firmware 318 only. Requires a separate scoped rename.
DefinitionBlock ("", "SSDT", 2, "VEGA", "X1PRW", 1)
{
    External (\_SB.PCI0.GP17.XHC1, DeviceObj) // Secondary controller
    External (\_SB.PCI0.GP17.XHC1.ZPRW, MethodObj) // Firmware implementation after rename

    Scope (\_SB.PCI0.GP17.XHC1)
    {
        Method (_PRW, 0, Serialized) // Retain the original zero-argument interface
        {
            If (_OSI ("Darwin"))
            {
                Return (Package (0x02) { 0x19, Zero })
            }

            Return (ZPRW ())
        }
    }
}
