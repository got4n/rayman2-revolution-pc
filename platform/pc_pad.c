#include <string.h>

#include "PC.h"
#include "pc_host.h"
#include "mods.h"

/* Port 0 is player 1 (the keyboard and the first controller), port 1 player 2 (the second controller, which
   Dogfight needs). */
int32_t pc_pad_read(int32_t port, PcPad *pad)
{
    uint8_t sticks[4];
    uint32_t buttons;

    memset(pad, 0, sizeof *pad);
    pad->leftX = pad->leftY = pad->rightX = pad->rightY = PC_PAD_AXIS_CENTER;
    if (port == 0) {
        buttons = revo_pad_buttons();
        revo_pad_sticks(sticks);
        if (revo_noclip_flying()) {
            buttons |= PC_PAD_L1 | PC_PAD_R1 | PC_PAD_L2 | PC_PAD_R2;
        }
    } else if (port != 1 || !revo_pad2(&buttons, sticks)) {
        return 0;
    }

    pad->buttons = (uint16_t) ~buttons;
    pad->rightX = sticks[0];
    pad->rightY = sticks[1];
    pad->leftX = sticks[2];
    pad->leftY = sticks[3];
    return 1;
}
