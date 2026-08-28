#include <stddef.h>

#include <frog/keyboard.h>

#define FROG_PS2_SET2_BREAK_PREFIX    0xf0u
#define FROG_PS2_SET2_EXTENDED_PREFIX 0xe0u
#define FROG_PS2_SET2_LEFT_SHIFT      0x12u
#define FROG_PS2_SET2_RIGHT_SHIFT     0x59u
#define FROG_PS2_SET2_CAPS_LOCK       0x58u

static bool frog_keyboard_lookup_ascii(
    uint8_t scancode,
    uint8_t *plain,
    uint8_t *shifted
)
{
    switch (scancode) {
    case 0x1cu: *plain = 'a'; *shifted = 'A'; return true;
    case 0x32u: *plain = 'b'; *shifted = 'B'; return true;
    case 0x21u: *plain = 'c'; *shifted = 'C'; return true;
    case 0x23u: *plain = 'd'; *shifted = 'D'; return true;
    case 0x24u: *plain = 'e'; *shifted = 'E'; return true;
    case 0x2bu: *plain = 'f'; *shifted = 'F'; return true;
    case 0x34u: *plain = 'g'; *shifted = 'G'; return true;
    case 0x33u: *plain = 'h'; *shifted = 'H'; return true;
    case 0x43u: *plain = 'i'; *shifted = 'I'; return true;
    case 0x3bu: *plain = 'j'; *shifted = 'J'; return true;
    case 0x42u: *plain = 'k'; *shifted = 'K'; return true;
    case 0x4bu: *plain = 'l'; *shifted = 'L'; return true;
    case 0x3au: *plain = 'm'; *shifted = 'M'; return true;
    case 0x31u: *plain = 'n'; *shifted = 'N'; return true;
    case 0x44u: *plain = 'o'; *shifted = 'O'; return true;
    case 0x4du: *plain = 'p'; *shifted = 'P'; return true;
    case 0x15u: *plain = 'q'; *shifted = 'Q'; return true;
    case 0x2du: *plain = 'r'; *shifted = 'R'; return true;
    case 0x1bu: *plain = 's'; *shifted = 'S'; return true;
    case 0x2cu: *plain = 't'; *shifted = 'T'; return true;
    case 0x3cu: *plain = 'u'; *shifted = 'U'; return true;
    case 0x2au: *plain = 'v'; *shifted = 'V'; return true;
    case 0x1du: *plain = 'w'; *shifted = 'W'; return true;
    case 0x22u: *plain = 'x'; *shifted = 'X'; return true;
    case 0x35u: *plain = 'y'; *shifted = 'Y'; return true;
    case 0x1au: *plain = 'z'; *shifted = 'Z'; return true;
    case 0x16u: *plain = '1'; *shifted = '!'; return true;
    case 0x1eu: *plain = '2'; *shifted = '@'; return true;
    case 0x26u: *plain = '3'; *shifted = '#'; return true;
    case 0x25u: *plain = '4'; *shifted = '$'; return true;
    case 0x2eu: *plain = '5'; *shifted = '%'; return true;
    case 0x36u: *plain = '6'; *shifted = '^'; return true;
    case 0x3du: *plain = '7'; *shifted = '&'; return true;
    case 0x3eu: *plain = '8'; *shifted = '*'; return true;
    case 0x46u: *plain = '9'; *shifted = '('; return true;
    case 0x45u: *plain = '0'; *shifted = ')'; return true;
    case 0x0eu: *plain = '`'; *shifted = '~'; return true;
    case 0x4eu: *plain = '-'; *shifted = '_'; return true;
    case 0x55u: *plain = '='; *shifted = '+'; return true;
    case 0x54u: *plain = '['; *shifted = '{'; return true;
    case 0x5bu: *plain = ']'; *shifted = '}'; return true;
    case 0x5du: *plain = '\\'; *shifted = '|'; return true;
    case 0x4cu: *plain = ';'; *shifted = ':'; return true;
    case 0x52u: *plain = '\''; *shifted = '"'; return true;
    case 0x41u: *plain = ','; *shifted = '<'; return true;
    case 0x49u: *plain = '.'; *shifted = '>'; return true;
    case 0x4au: *plain = '/'; *shifted = '?'; return true;
    case 0x29u: *plain = ' '; *shifted = ' '; return true;
    case 0x5au: *plain = '\r'; *shifted = '\r'; return true;
    case 0x66u: *plain = '\b'; *shifted = '\b'; return true;
    case 0x0du: *plain = '\t'; *shifted = '\t'; return true;
    case 0x76u: *plain = 0x1bu; *shifted = 0x1bu; return true;
    default: return false;
    }
}

static frog_key_code_t frog_keyboard_lookup_extended(uint8_t scancode)
{
    switch (scancode) {
    case 0x14u: return FROG_KEY_RIGHT_CONTROL;
    case 0x11u: return FROG_KEY_RIGHT_ALT;
    case 0x75u: return FROG_KEY_ARROW_UP;
    case 0x72u: return FROG_KEY_ARROW_DOWN;
    case 0x6bu: return FROG_KEY_ARROW_LEFT;
    case 0x74u: return FROG_KEY_ARROW_RIGHT;
    case 0x6cu: return FROG_KEY_HOME;
    case 0x69u: return FROG_KEY_END;
    case 0x70u: return FROG_KEY_INSERT;
    case 0x71u: return FROG_KEY_DELETE;
    case 0x7du: return FROG_KEY_PAGE_UP;
    case 0x7au: return FROG_KEY_PAGE_DOWN;
    default: return FROG_KEY_UNKNOWN;
    }
}

void frog_keyboard_init(frog_keyboard_state_t *state)
{
    if (state == NULL) {
        return;
    }

    state->break_pending = false;
    state->extended_pending = false;
    state->left_shift = false;
    state->right_shift = false;
    state->caps_lock = false;
}

frog_keyboard_decode_result_t frog_keyboard_decode_set2(
    frog_keyboard_state_t *state,
    uint8_t scancode_byte,
    frog_keyboard_event_t *event
)
{
    bool shifted;
    uint8_t plain = 0u;
    uint8_t shifted_ascii = 0u;

    if (state == NULL || event == NULL) {
        return FROG_KEYBOARD_DECODE_ERROR;
    }
    if (scancode_byte == FROG_PS2_SET2_EXTENDED_PREFIX) {
        if (state->extended_pending || state->break_pending) {
            frog_keyboard_init(state);
            return FROG_KEYBOARD_DECODE_ERROR;
        }
        state->extended_pending = true;
        return FROG_KEYBOARD_DECODE_PENDING;
    }
    if (scancode_byte == FROG_PS2_SET2_BREAK_PREFIX) {
        if (state->break_pending) {
            frog_keyboard_init(state);
            return FROG_KEYBOARD_DECODE_ERROR;
        }
        state->break_pending = true;
        return FROG_KEYBOARD_DECODE_PENDING;
    }

    event->key = FROG_KEY_UNKNOWN;
    event->scancode = scancode_byte;
    event->ascii = 0u;
    event->pressed = !state->break_pending;
    event->extended = state->extended_pending;
    state->break_pending = false;
    state->extended_pending = false;

    if (event->extended) {
        event->key = frog_keyboard_lookup_extended(scancode_byte);
        return FROG_KEYBOARD_DECODE_EVENT;
    }

    if (scancode_byte == FROG_PS2_SET2_LEFT_SHIFT) {
        state->left_shift = event->pressed;
        event->key = FROG_KEY_LEFT_SHIFT;
        return FROG_KEYBOARD_DECODE_EVENT;
    }
    if (scancode_byte == FROG_PS2_SET2_RIGHT_SHIFT) {
        state->right_shift = event->pressed;
        event->key = FROG_KEY_RIGHT_SHIFT;
        return FROG_KEYBOARD_DECODE_EVENT;
    }
    if (scancode_byte == FROG_PS2_SET2_CAPS_LOCK) {
        if (event->pressed) {
            state->caps_lock = !state->caps_lock;
        }
        event->key = FROG_KEY_CAPS_LOCK;
        return FROG_KEYBOARD_DECODE_EVENT;
    }
    if (scancode_byte == 0x14u) {
        event->key = FROG_KEY_LEFT_CONTROL;
        return FROG_KEYBOARD_DECODE_EVENT;
    }
    if (scancode_byte == 0x11u) {
        event->key = FROG_KEY_LEFT_ALT;
        return FROG_KEYBOARD_DECODE_EVENT;
    }
    if (!frog_keyboard_lookup_ascii(scancode_byte, &plain, &shifted_ascii)) {
        return FROG_KEYBOARD_DECODE_EVENT;
    }

    event->key = (frog_key_code_t)plain;
    if (!event->pressed) {
        return FROG_KEYBOARD_DECODE_EVENT;
    }

    shifted = state->left_shift || state->right_shift;
    if (plain >= (uint8_t)'a' && plain <= (uint8_t)'z') {
        event->ascii = (shifted != state->caps_lock) ? shifted_ascii : plain;
    } else {
        event->ascii = shifted ? shifted_ascii : plain;
    }
    return FROG_KEYBOARD_DECODE_EVENT;
}

bool frog_keyboard_feed_set2(
    frog_keyboard_state_t *state,
    uint8_t scancode_byte,
    frog_keyboard_event_t *event
)
{
    return frog_keyboard_decode_set2(state, scancode_byte, event) ==
           FROG_KEYBOARD_DECODE_EVENT;
}
