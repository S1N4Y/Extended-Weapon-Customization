/* Added magazines: adds new magazines to the game without replacing any. One magazine = one line of MAGS.
 * Today, for the AdB FRA: 45 wide magazines, 60 drums and 100 double drums; for the Duke 556 and the Vom Feuer VF-G1: 60 wide magazines, 75 drums and 150 double drums; for the AK and the Kozlov Hind (same models, same assembly): 75 drums, 75 U-shaped magazines and 150 double drums (metal, polymer).
 * The record of an original magazine is copied, and it is the copy that gets changed (capacity, 3D model, textures),
 * then entered in the game's lists and in the "magazine" drawer of its weapon (WEAPONS table).
 * A magazine the game refuses is skipped, the others are still added.
 * Everything happens in memory, at every start. No game file changed, no game code changed.
 * Three game functions are called: its allocator, the one that registers the model of a look, and
 * the one that finds a model already registered (when a save is loaded again).
 * A save made with an added magazine is read just before its record exists: the plugin then fills in
 * the record's address, left empty in the inventory object of that magazine, and nothing else.
 *
 * More things it does:
 * - Reloading: as long as the AK in hand has an added magazine (the script says so), the game's animation records
 *   point to the animations made for it (reload_ak75, reload_ak150, reload_aku). Otherwise they go back to the game's.
 *   An animation is only pointed to if the game really has it in memory: without the .zcd files, nothing changes.
 * - Attach point: the weapon carried on the back hangs from a bone added to the magazine model (a little further from
 *   the body, rotated). Each model has several bones to choose from; the script says which one. Without them, nothing is added.
 * - Front hand: the hand rests on an invisible "box" of the handguard. The game has one copy per weapon, and a
 *   command to move it. With a foregrip, it stays where the game puts it. With a double drum, the one of the AK in hand is moved forward a few centimetres.
 * Seven more game functions are called: two that look for an animation already loaded, five for these boxes.
 * To remove it: take these magazines off, save, close the game, delete ak_tambours.asi. */
#include <vise.h>
#include <string.h>
#ifdef TAMB_TEST
#include "test_os.h"
#else
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

#define GAME_IMAGE_BASE 0x5649534547424153ull
#define BLOB_RVA 0x0AB83EC0u
#define PIECES_RVA 0x0A922F88u /* catalogue of weapon parts */
#define WEAPONS_RVA 0x0A922FC0u /* catalogue of weapons */
#define LOOKS_RVA 0x08568320u  /* catalogue of looks */
#define MODELS_RVA 0x085683D8u /* catalogue of models */
#define ALLOC_RVA 0x04D9C140u  /* (alignment, size) */
#define LINK_RVA 0x032C7910u   /* (look entry): registers its model */
#define KNOWN_RVA 0x000BF810u  /* (name, 0, 0): model already registered, or nothing */
#define PIECE_VT 0x063E5410u
#define LOOK_VT 0x063E47F0u
#define MODEL_VT 0x063E5950u
#define ASSEMBLY_VT 0x063E3CE0u
#define SLOT_MAGAZINE 0xDA748070u
#define CLIP_SIZE 0xE4DF46D5DE83B1EDull
#define N ((int)(sizeof MAGS / sizeof MAGS[0]))
#define MAX_MAGS 32
#define MAX_DOORS 40
#define INVENTORIES_RVA 0x0A922BD8u /* all inventories */
#define PART_VT 0x06396B00u         /* "weapon part" inventory object */
/* attach points */
#define HOOKS_RVA 0x08568370u     /* catalogue of attach points */
#define NAME_VT 0x066220F0u       /* attribute whose value is a name */
#define CONTEXT 0xE4DF46D5u       /* "default" */
#define HOOK_BACK 0xFE82589Fu     /* attach point on the back */
#define BONE_HOLSTER 0xDA68403Au  /* Wpn_Holster: the game's bone */
#define ATTR_BACK 0x23D72EA6u     /* ak_tambours_dos */
/* animations */
#define GESTURES_RVA 0x07C26480u /* animation records, by collection */
#define SETS_RVA 0x0AB73AE8u     /* animation sets */
#define FINDSET_RVA 0x00212360u  /* (&result, animation set) */
#define GETCLIP_RVA 0x003854C0u  /* (set found, &animation): the animation if it is in memory, or nothing */

/* front hand */
#define BOX_BASE_RVA 0x0001C590u /* (boxes, name): the box as stored with the model, or nothing */
#define BOX_OF_RVA 0x002298C0u   /* (object number): its boxes, or nothing */
#define BOX_POS_RVA 0x03197880u  /* (object number, name, &position) */
#define OBJECT_RVA 0x00C51680u   /* (&script handle): the object, or nothing */
#define PED_NATIVE 0x6471F11FF69D8A77ull    /* PLAYER::PLAYER_PED_ID */
#define WEAPON_NATIVE 0x650F4A03C4C6F56Cull /* WEAPON::GET_CURRENT_PED_WEAPON_ENTITY_INDEX */
#define BOX_TURN_RVA 0x03197810u /* (object number, name, &rotation) */
#define FRONT_MAX 4

typedef struct {
    uint32_t weapon;   /* weapon */
    uint64_t assembly; /* its assembly */
    uint32_t doors;    /* number of original magazines */
    uint32_t mixed;    /* among them, gates whose condition accepts several parts */
} gun_t;

static const gun_t WEAPONS[] = {
    {0x5DD5E66Du, 0x5BE9BDCB919167B9ull, 6, 0}, /* AK */
    {0x01B42DD9u, 0x5BE9BDCB919167B9ull, 6, 0}, /* Kozlov Hind: same assembly, only its list of parts has to be completed */
    {0x298D4E30u, 0x012767AF53C63FA2ull, 6, 0}, /* Duke 556 */
    {0xB371B958u, 0x3D42DEC6DEA92C08ull, 6, 1}, /* Vom Feuer VF-G1: one of its 30-round models is used by two parts */
    {0x1CDD313Eu, 0xB397B1C8817981BEull, 6, 0}, /* Hillinger Heathen */
    {0xD20C3144u, 0x90DC9A75A38A46E1ull, 3, 0}, /* AdB FRA: three magazines of its own */
};
#define GUNS ((int)(sizeof WEAPONS / sizeof WEAPONS[0]))

typedef struct {
    int gun;         /* line of WEAPONS */
    uint32_t was, size; /* capacity of the copied record, wanted capacity */
    uint32_t from, piece, from_look, look, name32;
    uint64_t from_model, model;
    float lo[3], hi[3];
    uint64_t from_files[3], files[3]; /* 3D files: _hi, _mid, base */
    uint64_t from_tex[3], tex[3];     /* textures: gloss, wear, normal */
    int motion;                       /* kind: AK 1 drum, 2 double drum, 3 U-shaped magazine; Duke 4 wide, 5 drum, 6 double drum; VF-G1 7, 8, 9 and Heathen 10, 11, 12; FRA 13, 14, 15, likewise */
} mag_t;

static const mag_t MAGS[] = {
    /* metal drum */
    {0, 40, 75, 0x9B29FE0Bu, 0x87F4712Eu, 0x04FCA9C6u, 0x682BA3A7u, 0x7C160306u, 0x7A51A9F2EB712548ull, 0x8883A45D10D287FDull,
     {-0.041f, -0.069f, -0.196f}, {0.088f, 0.069f, 0.007f}, {0x07D648A2504B5ECDull, 0x8C75193D17178426ull, 0x7A51A9F2EB712548ull},
     {0x3CF3EC1249E80E40ull, 0xD0A81209CC69B622ull, 0x8883A45D10D287FDull},
     {0x6F625DA1591EF2C4ull, 0x286991AB40B7C7F1ull, 0x3E859670AEDEC1B7ull},
     {0xFFFF7CA7C07A45F7ull, 0xFFFFF5A491C91FFDull, 0xFFFFCBCC562CF46Cull}, 1},
    /* polymer drum */
    {0, 40, 75, 0x5376EE76u, 0x9EFE9441u, 0x167C4036u, 0xAB73F04Fu, 0xB8CE7C76u, 0xFBB1BF19E6AE56EFull, 0x81A10E9F019AA089ull,
     {-0.041f, -0.070f, -0.196f}, {0.089f, 0.070f, 0.006f}, {0x0360AB019B80E08Aull, 0x71E8125F9AC9A5A6ull, 0xFBB1BF19E6AE56EFull},
     {0x31570662BE2A5B02ull, 0xDBD0D1D4B1F7C9CCull, 0x81A10E9F019AA089ull},
     {0x5D56E61DD1E0E41Cull, 0x8019F90E9AE0C0AFull, 0x9BBA0837E7DBA890ull},
     {0xFFFF8E404327F255ull, 0xFFFFA898CFA9B6B0ull, 0xFFFF95B7F7F87F8Dull}, 1},
    /* metal U-shaped magazine */
    {0, 40, 75, 0x9B29FE0Bu, 0xBD187624u, 0x04FCA9C6u, 0x43B68569u, 0xA700D8DBu, 0x7A51A9F2EB712548ull, 0xA8E74292EA286B08ull,
     {-0.041f, -0.013f, -0.260f}, {0.446f, 0.013f, 0.007f}, {0x07D648A2504B5ECDull, 0x8C75193D17178426ull, 0x7A51A9F2EB712548ull},
     {0x89840A8A8DCEBB55ull, 0x23D07E0D7FE0624Cull, 0xA8E74292EA286B08ull},
     {0x6F625DA1591EF2C4ull, 0x286991AB40B7C7F1ull, 0x3E859670AEDEC1B7ull},
     {0xFFFF9798408E3BA8ull, 0xFFFF7B9D86B7FAF3ull, 0xFFFF87560178DA9Cull}, 3},
    /* polymer U-shaped magazine */
    {0, 40, 75, 0x5376EE76u, 0x8B46F83Bu, 0x167C4036u, 0x1EC046CBu, 0x95F5B6CDu, 0xFBB1BF19E6AE56EFull, 0x93106BD474B1694Cull,
     {-0.041f, -0.014f, -0.256f}, {0.447f, 0.014f, 0.006f}, {0x0360AB019B80E08Aull, 0x71E8125F9AC9A5A6ull, 0xFBB1BF19E6AE56EFull},
     {0x3A86CD48505F243Aull, 0x9516512E86080060ull, 0x93106BD474B1694Cull},
     {0x5D56E61DD1E0E41Cull, 0x8019F90E9AE0C0AFull, 0x9BBA0837E7DBA890ull},
     {0xFFFFDC2B000482CDull, 0xFFFFDAA17EAF4D6Cull, 0xFFFF83322B7350AEull}, 3},
    /* metal double drum */
    {0, 40, 150, 0x9B29FE0Bu, 0x88A72C6Cu, 0x04FCA9C6u, 0x24FEB3B7u, 0x839F1220u, 0x7A51A9F2EB712548ull, 0x3B157A2EC4286E77ull,
     {-0.042f, -0.138f, -0.128f}, {0.075f, 0.138f, 0.007f}, {0x07D648A2504B5ECDull, 0x8C75193D17178426ull, 0x7A51A9F2EB712548ull},
     {0xDE392208E2B24A7Aull, 0x8EF56DB668154308ull, 0x3B157A2EC4286E77ull},
     {0x6F625DA1591EF2C4ull, 0x286991AB40B7C7F1ull, 0x3E859670AEDEC1B7ull},
     {0xFFFFB6787FEDFA94ull, 0xFFFFDE9FE6D0B81Dull, 0xFFFFE18EB3A0E3B9ull}, 2},
    /* polymer double drum */
    {0, 40, 150, 0x5376EE76u, 0xB07A3E19u, 0x167C4036u, 0x49460FCDu, 0x75A6F4D0u, 0xFBB1BF19E6AE56EFull, 0xE48E698D56AD4A63ull,
     {-0.043f, -0.139f, -0.129f}, {0.075f, 0.139f, 0.006f}, {0x0360AB019B80E08Aull, 0x71E8125F9AC9A5A6ull, 0xFBB1BF19E6AE56EFull},
     {0x97DB90E2FA9F1333ull, 0x64C93F7651B715A2ull, 0xE48E698D56AD4A63ull},
     {0x5D56E61DD1E0E41Cull, 0x8019F90E9AE0C0AFull, 0x9BBA0837E7DBA890ull},
     {0xFFFF6C67A31504DBull, 0xFFFF7D57F142CEFBull, 0xFFFFB672BC3AB62Dull}, 2},
    /* Duke 556: metal wide magazine */
    {2, 40, 60, 0xE353389Du, 0xB449C107u, 0xB6AADB0Fu, 0x5108F849u, 0x9C3D55BCu, 0x8EA95A543D9F3824ull, 0xCA00150A96264ED4ull,
     {-0.033f, -0.022f, -0.219f}, {0.064f, 0.022f, 0.005f}, {0x81A38307D956D661ull, 0x13FFDFB845528FC5ull, 0x8EA95A543D9F3824ull},
     {0x0104EC495E2F1AA4ull, 0xFD8861C4A1588F14ull, 0xCA00150A96264ED4ull},
     {0x21D2CE7F2DDB512Aull, 0x709777C588CA230Bull, 0xADC0736349DE3C5Aull},
     {0xFFFFCD447D2E4880ull, 0xFFFFF5B2E725BEAFull, 0xFFFFE6F5614CC492ull}, 4},
    /* Duke 556: polymer wide magazine */
    {2, 40, 60, 0xD5149C20u, 0xBA583229u, 0xC8F37FA0u, 0x2FE7AA98u, 0xA9C0F0C3u, 0x3E13518796C2DF97ull, 0x061DCF58E6ECA327ull,
     {-0.035f, -0.024f, -0.219f}, {0.064f, 0.024f, 0.004f}, {0x32A3CAA75F185F86ull, 0x85C4FC22101D35F4ull, 0x3E13518796C2DF97ull},
     {0xC00018C2F3F22C70ull, 0xD2F9F8987A35E98Full, 0x061DCF58E6ECA327ull},
     {0x723761FE08C63399ull, 0xD0C13CF2020B2556ull, 0x76F78D85556EE9F8ull},
     {0xFFFF986639059BC3ull, 0xFFFFEB2A9B5D0C5Eull, 0xFFFF92F86F99ECBDull}, 4},
    /* Duke 556: metal drum */
    {2, 40, 75, 0xE353389Du, 0xF75464F9u, 0xB6AADB0Fu, 0x6020BB9Du, 0xF24244E8u, 0x8EA95A543D9F3824ull, 0x96508D0733FEA0EDull,
     {-0.034f, -0.066f, -0.209f}, {0.069f, 0.066f, 0.005f}, {0x81A38307D956D661ull, 0x13FFDFB845528FC5ull, 0x8EA95A543D9F3824ull},
     {0xC1342B177C65556Full, 0x02E1037F71D2B6C6ull, 0x96508D0733FEA0EDull},
     {0x21D2CE7F2DDB512Aull, 0x709777C588CA230Bull, 0xADC0736349DE3C5Aull},
     {0xFFFF6ADB47B0180Cull, 0xFFFFF1B20F26EBFFull, 0xFFFFC5D647DC69B3ull}, 5},
    /* Duke 556: polymer drum */
    {2, 40, 75, 0xD5149C20u, 0xE8E495C3u, 0xC8F37FA0u, 0x0993A35Eu, 0xDD8B1B7Au, 0x3E13518796C2DF97ull, 0xA1806BDEEC24F0F1ull,
     {-0.035f, -0.067f, -0.210f}, {0.070f, 0.067f, 0.004f}, {0x32A3CAA75F185F86ull, 0x85C4FC22101D35F4ull, 0x3E13518796C2DF97ull},
     {0x51455F8F6D32529Aull, 0xF1D221F13D50E297ull, 0xA1806BDEEC24F0F1ull},
     {0x723761FE08C63399ull, 0xD0C13CF2020B2556ull, 0x76F78D85556EE9F8ull},
     {0xFFFFE0D2F6756363ull, 0xFFFFEE92727D7ED9ull, 0xFFFF7062AA2C91F0ull}, 5},
    /* Duke 556: metal double drum */
    {2, 40, 150, 0xE353389Du, 0xBE5C4DDEu, 0xB6AADB0Fu, 0x7E080449u, 0x35991A3Cu, 0x8EA95A543D9F3824ull, 0x8F39811C9DEFDCEAull,
     {-0.055f, -0.140f, -0.122f}, {0.049f, 0.140f, 0.005f}, {0x81A38307D956D661ull, 0x13FFDFB845528FC5ull, 0x8EA95A543D9F3824ull},
     {0xEFC80006E9A744A7ull, 0xF279B30B6A91D69Cull, 0x8F39811C9DEFDCEAull},
     {0x21D2CE7F2DDB512Aull, 0x709777C588CA230Bull, 0xADC0736349DE3C5Aull},
     {0xFFFFD868B5F35665ull, 0xFFFFB357FFF15016ull, 0xFFFFD0F98FEC06F6ull}, 6},
    /* Duke 556: polymer double drum */
    {2, 40, 150, 0xD5149C20u, 0xA2069B7Eu, 0xC8F37FA0u, 0x12080AD3u, 0x411C3142u, 0x3E13518796C2DF97ull, 0x28D6E4102123F586ull,
     {-0.057f, -0.138f, -0.122f}, {0.049f, 0.138f, 0.004f}, {0x32A3CAA75F185F86ull, 0x85C4FC22101D35F4ull, 0x3E13518796C2DF97ull},
     {0x967BA3E10D92F0CCull, 0x1819B6828D19A459ull, 0x28D6E4102123F586ull},
     {0x723761FE08C63399ull, 0xD0C13CF2020B2556ull, 0x76F78D85556EE9F8ull},
     {0xFFFF8E7F57AEDBB5ull, 0xFFFFD6C0C1A08926ull, 0xFFFFBDBDC029C87Aull}, 6},
    /* VF-G1: metal wide magazine */
    {3, 40, 60, 0x1A860E8Du, 0xEADC70CAu, 0xB6AADB0Fu, 0x73F928D3u, 0xD676C956u, 0x8EA95A543D9F3824ull, 0x5B1EB13F2724D57Bull,
     {-0.033f, -0.023f, -0.219f}, {0.064f, 0.023f, 0.005f}, {0x81A38307D956D661ull, 0x13FFDFB845528FC5ull, 0x8EA95A543D9F3824ull},
     {0xC5D2ECC45A08B8FFull, 0xB86B2A278D9256A9ull, 0x5B1EB13F2724D57Bull},
     {0x21D2CE7F2DDB512Aull, 0x709777C588CA230Bull, 0xADC0736349DE3C5Aull},
     {0xFFFFB3BFDB7F1298ull, 0xFFFF72C87B7DDC20ull, 0xFFFFE1135386AD01ull}, 7},
    /* VF-G1: polymer wide magazine */
    {3, 40, 60, 0x24782271u, 0xF0AD49EFu, 0xC8F37FA0u, 0x53DCD986u, 0xE6E96A3Bu, 0x3E13518796C2DF97ull, 0xD25595D790C450E8ull,
     {-0.035f, -0.024f, -0.219f}, {0.064f, 0.024f, 0.004f}, {0x32A3CAA75F185F86ull, 0x85C4FC22101D35F4ull, 0x3E13518796C2DF97ull},
     {0xC1137CAFFEEF8492ull, 0xE02CDEEBFA159EC5ull, 0xD25595D790C450E8ull},
     {0x723761FE08C63399ull, 0xD0C13CF2020B2556ull, 0x76F78D85556EE9F8ull},
     {0xFFFF8EDD05BC114Full, 0xFFFF72F4139C11DEull, 0xFFFFD595B47183FEull}, 7},
    /* VF-G1: metal drum */
    {3, 40, 75, 0x1A860E8Du, 0xE2B7007Fu, 0xB6AADB0Fu, 0x1C11FA80u, 0xB9B5618Fu, 0x8EA95A543D9F3824ull, 0xD9C04823EF7312DAull,
     {-0.034f, -0.064f, -0.209f}, {0.069f, 0.064f, 0.005f}, {0x81A38307D956D661ull, 0x13FFDFB845528FC5ull, 0x8EA95A543D9F3824ull},
     {0xA1BA7EFAE32A3F74ull, 0x7D9E232743425DC7ull, 0xD9C04823EF7312DAull},
     {0x21D2CE7F2DDB512Aull, 0x709777C588CA230Bull, 0xADC0736349DE3C5Aull},
     {0xFFFFEA2D29660C3Aull, 0xFFFFA77BC5C5984Eull, 0xFFFF746C16D942A1ull}, 8},
    /* VF-G1: polymer drum */
    {3, 40, 75, 0x24782271u, 0xAEF0F9F7u, 0xC8F37FA0u, 0x371F52F2u, 0xAB8FC544u, 0x3E13518796C2DF97ull, 0xAFE462DC016C360Aull,
     {-0.035f, -0.065f, -0.205f}, {0.070f, 0.065f, 0.004f}, {0x32A3CAA75F185F86ull, 0x85C4FC22101D35F4ull, 0x3E13518796C2DF97ull},
     {0x0CD148BB5ACF3C44ull, 0x980F9E542E29F121ull, 0xAFE462DC016C360Aull},
     {0x723761FE08C63399ull, 0xD0C13CF2020B2556ull, 0x76F78D85556EE9F8ull},
     {0xFFFFBAF2AFD8394Bull, 0xFFFFF6E1C4A1032Eull, 0xFFFFA53C4DBB1F4Aull}, 8},
    /* VF-G1: metal double drum */
    {3, 40, 150, 0x1A860E8Du, 0xA42E7401u, 0xB6AADB0Fu, 0x1B5D01E6u, 0x9021CBD4u, 0x8EA95A543D9F3824ull, 0x7219A9E49E9E6691ull,
     {-0.055f, -0.137f, -0.122f}, {0.049f, 0.137f, 0.005f}, {0x81A38307D956D661ull, 0x13FFDFB845528FC5ull, 0x8EA95A543D9F3824ull},
     {0xD97D44B10D326B23ull, 0x31F87C79A1152898ull, 0x7219A9E49E9E6691ull},
     {0x21D2CE7F2DDB512Aull, 0x709777C588CA230Bull, 0xADC0736349DE3C5Aull},
     {0xFFFFC57B3D2DFCCEull, 0xFFFFD6995BE0DD0Cull, 0xFFFFC17C4211DE4Bull}, 9},
    /* VF-G1: polymer double drum */
    {3, 40, 150, 0x24782271u, 0x8B068C61u, 0xC8F37FA0u, 0x5121FC21u, 0xA594F6BAu, 0x3E13518796C2DF97ull, 0xA75D8DBA028A2206ull,
     {-0.059f, -0.138f, -0.122f}, {0.049f, 0.138f, 0.004f}, {0x32A3CAA75F185F86ull, 0x85C4FC22101D35F4ull, 0x3E13518796C2DF97ull},
     {0xD070B9DE75C4E292ull, 0x1043525E58B2DEB3ull, 0xA75D8DBA028A2206ull},
     {0x723761FE08C63399ull, 0xD0C13CF2020B2556ull, 0x76F78D85556EE9F8ull},
     {0xFFFF84D5FEC5CB3Aull, 0xFFFFD12DFD500F44ull, 0xFFFFFDCD43ED4CB5ull}, 9},
    /* Heathen: metal wide magazine */
    {4, 40, 60, 0x06B773C3u, 0xE426FF44u, 0xB6AADB0Fu, 0x1F1A5DF5u, 0x09BCF58Au, 0x8EA95A543D9F3824ull, 0x5495D40DBB06E78Bull,
     {-0.033f, -0.023f, -0.219f}, {0.065f, 0.023f, 0.005f}, {0x81A38307D956D661ull, 0x13FFDFB845528FC5ull, 0x8EA95A543D9F3824ull},
     {0xFED2E60510EF266Aull, 0x3A9828DB3C2BB3C0ull, 0x5495D40DBB06E78Bull},
     {0x21D2CE7F2DDB512Aull, 0x709777C588CA230Bull, 0xADC0736349DE3C5Aull},
     {0xFFFFFA42C54167EDull, 0xFFFF9A1FD84BF96Aull, 0xFFFFCB9ABDB53E61ull}, 10},
    /* Heathen: polymer wide magazine */
    {4, 40, 60, 0x98901776u, 0x98168F53u, 0xC8F37FA0u, 0x6B20496Au, 0xFA5456B9u, 0x3E13518796C2DF97ull, 0xB7ABDA06430F1067ull,
     {-0.035f, -0.024f, -0.215f}, {0.067f, 0.024f, 0.004f}, {0x32A3CAA75F185F86ull, 0x85C4FC22101D35F4ull, 0x3E13518796C2DF97ull},
     {0x27F774373CE305DDull, 0x57EFF5D982581A64ull, 0xB7ABDA06430F1067ull},
     {0x723761FE08C63399ull, 0xD0C13CF2020B2556ull, 0x76F78D85556EE9F8ull},
     {0xFFFFABD774DA93E4ull, 0xFFFF7D4F42533580ull, 0xFFFFEC22AFEA06E9ull}, 10},
    /* Heathen: metal drum */
    {4, 40, 75, 0x06B773C3u, 0xB3EB3AD1u, 0xB6AADB0Fu, 0x3452CEB4u, 0xCE108B29u, 0x8EA95A543D9F3824ull, 0x991613A06A8F05A5ull,
     {-0.034f, -0.065f, -0.210f}, {0.070f, 0.065f, 0.005f}, {0x81A38307D956D661ull, 0x13FFDFB845528FC5ull, 0x8EA95A543D9F3824ull},
     {0x6A7EC45A9103F795ull, 0x2D0D7F86B3D28DB2ull, 0x991613A06A8F05A5ull},
     {0x21D2CE7F2DDB512Aull, 0x709777C588CA230Bull, 0xADC0736349DE3C5Aull},
     {0xFFFFAE7B230F114Cull, 0xFFFFB5188598A186ull, 0xFFFFDB65E024B4E0ull}, 11},
    /* Heathen: polymer drum */
    {4, 40, 75, 0x98901776u, 0xDBE058B6u, 0xC8F37FA0u, 0x1EF4373Du, 0xBD53E9ACu, 0x3E13518796C2DF97ull, 0xC259478C45ADF6CBull,
     {-0.035f, -0.061f, -0.209f}, {0.069f, 0.061f, 0.004f}, {0x32A3CAA75F185F86ull, 0x85C4FC22101D35F4ull, 0x3E13518796C2DF97ull},
     {0xD792F731630E5AFCull, 0xACA51A00F968B5F9ull, 0xC259478C45ADF6CBull},
     {0x723761FE08C63399ull, 0xD0C13CF2020B2556ull, 0x76F78D85556EE9F8ull},
     {0xFFFF906CB929F420ull, 0xFFFFBCFF0B0D178Aull, 0xFFFF9BADB0ED12B0ull}, 11},
    /* AdB FRA: metal wide magazine */
    {5, 30, 45, 0xAB6499DCu, 0xC7280175u, 0xB604EA55u, 0x20C35654u, 0x0D8BD1A6u, 0xD334FE4E43E2580Dull, 0xC00CC7606EDBD510ull,
     {-0.043f, -0.024f, -0.204f}, {0.043f, 0.024f, 0.001f}, {0x664A6199517F283Cull, 0x02066DB1B7E1E9F7ull, 0xD334FE4E43E2580Dull},
     {0x282FB1CEF0CFAB53ull, 0xAAF3C4CEC7C78C83ull, 0xC00CC7606EDBD510ull},
     {0x820283E186A713A5ull, 0x4B983B190BCB0A02ull, 0xAFBB94A1E7EB1F2Dull},
     {0xFFFFC9E113969F50ull, 0xFFFF98667BFCA625ull, 0xFFFF71ABFF581210ull}, 13},
    /* AdB FRA: polymer wide magazine */
    {5, 30, 45, 0xAB6499DCu, 0xB13A0C7Du, 0xB604EA55u, 0x25A1F520u, 0x1DCE722Bu, 0xD334FE4E43E2580Dull, 0x04D8A23037E148A8ull,
     {-0.044f, -0.025f, -0.204f}, {0.044f, 0.025f, 0.001f}, {0x664A6199517F283Cull, 0x02066DB1B7E1E9F7ull, 0xD334FE4E43E2580Dull},
     {0x29C00AC159C47C25ull, 0x81155C8335093423ull, 0x04D8A23037E148A8ull},
     {0x820283E186A713A5ull, 0x4B983B190BCB0A02ull, 0xAFBB94A1E7EB1F2Dull},
     {0xFFFF968C93AE7B10ull, 0xFFFFCEADC82DD45Cull, 0xFFFF7C2E59DFE978ull}, 13},
    /* AdB FRA: metal drum */
    {5, 30, 60, 0xAB6499DCu, 0xAB41837Fu, 0xB604EA55u, 0x513107A7u, 0xD2D15E76u, 0xD334FE4E43E2580Dull, 0x34D45E1013BF7844ull,
     {-0.042f, -0.063f, -0.184f}, {0.060f, 0.063f, 0.001f}, {0x664A6199517F283Cull, 0x02066DB1B7E1E9F7ull, 0xD334FE4E43E2580Dull},
     {0x726C707B900D3A7Aull, 0x340E5BFDDFA39677ull, 0x34D45E1013BF7844ull},
     {0x820283E186A713A5ull, 0x4B983B190BCB0A02ull, 0xAFBB94A1E7EB1F2Dull},
     {0xFFFFB4DC0DCEE42Cull, 0xFFFFE0F9E58D45A3ull, 0xFFFFC561347C71EDull}, 14},
    /* AdB FRA: polymer drum */
    {5, 30, 60, 0xAB6499DCu, 0x94A65C57u, 0xB604EA55u, 0x26C66AA6u, 0x190B6AE9u, 0xD334FE4E43E2580Dull, 0x1548272D25D014C1ull,
     {-0.042f, -0.060f, -0.182f}, {0.058f, 0.060f, 0.001f}, {0x664A6199517F283Cull, 0x02066DB1B7E1E9F7ull, 0xD334FE4E43E2580Dull},
     {0xC6C9CC99B633727Aull, 0x1514B98813867B27ull, 0x1548272D25D014C1ull},
     {0x820283E186A713A5ull, 0x4B983B190BCB0A02ull, 0xAFBB94A1E7EB1F2Dull},
     {0xFFFFAD767E128F3Aull, 0xFFFF988393037877ull, 0xFFFFF2E104043A63ull}, 14},
    /* AdB FRA: metal double drum */
    {5, 30, 100, 0xAB6499DCu, 0xE6A8A36Du, 0xB604EA55u, 0x529C9690u, 0xBB93B133u, 0xD334FE4E43E2580Dull, 0x83F1923514C3BE41ull,
     {-0.042f, -0.118f, -0.155f}, {0.060f, 0.118f, 0.001f}, {0x664A6199517F283Cull, 0x02066DB1B7E1E9F7ull, 0xD334FE4E43E2580Dull},
     {0x81427AD52B3709F1ull, 0x32B861F5B42DD4EAull, 0x83F1923514C3BE41ull},
     {0x820283E186A713A5ull, 0x4B983B190BCB0A02ull, 0xAFBB94A1E7EB1F2Dull},
     {0xFFFFD7B34689EB83ull, 0xFFFFB7E308B35436ull, 0xFFFFA9885CC983B7ull}, 15},
    /* AdB FRA: polymer double drum */
    {5, 30, 100, 0xAB6499DCu, 0xE4BD4012u, 0xB604EA55u, 0x3D22D349u, 0x95E2E5D2u, 0xD334FE4E43E2580Dull, 0x0B2D17C4C40249D6ull,
     {-0.042f, -0.114f, -0.154f}, {0.059f, 0.114f, 0.001f}, {0x664A6199517F283Cull, 0x02066DB1B7E1E9F7ull, 0xD334FE4E43E2580Dull},
     {0x4D9A927B273F0893ull, 0x4DE03BC1297261B5ull, 0x0B2D17C4C40249D6ull},
     {0x820283E186A713A5ull, 0x4B983B190BCB0A02ull, 0xAFBB94A1E7EB1F2Dull},
     {0xFFFFD29FEF8417E8ull, 0xFFFFCD4FADC1B877ull, 0xFFFFF459827D2601ull}, 15},
};
typedef char trop_de_chargeurs[sizeof MAGS / sizeof MAGS[0] <= MAX_MAGS ? 1 : -1];

/* Bones to choose from on the back. 0: the game's; then the ones added to the models: Wpn_Holster_Mod1, _Mod2, _Mod3.
 * How many there are depends on the kind of magazine (motion column). */
static const uint32_t BONES[4] = {BONE_HOLSTER, 0xBFFB4620u, 0x86F55415u, 0x79B33991u};
#define KINDS 16
static const int CHOICES[KINDS] = {0, 3, 3, 2, 0, 3, 3, 0, 3, 3, 0, 3, 0, 0, 3, 3}; /* nothing, drum, double drum, U; Duke, VF-G1, Heathen then FRA: wide, drum, double drum (dropped on the Heathen) */
/* animation family of a kind of magazine (1 and up): 0 AK and Hind, 1 Duke, 2 VF-G1, 3 Heathen, 4 FRA */
static int family(int kind) { return (kind - 1) / 3; }
/* Front hand, double drum: forward shift in metres. 0: the game's position. */
static const float FORWARD[FRONT_MAX + 1] = {0.f, 0.03f, 0.045f, 0.06f, 0.075f};
/* Kozlov Hind: the hand rests against the magazine, on a shorter handguard. Forward shift for the drum and the double drum. */
static const float ON_HIND[FRONT_MAX + 1] = {0.f, 0.055f, 0.075f, 0.09f, 0.105f};
/* Handguard boxes where the front hand rests: held and aiming, then weapon drawn, then two variants */
static const uint32_t BOXES[] = {0x6E9CCC78u, 0xCB3BD7F8u, 0x6F8E4152u, 0x33CA5477u};
#define NBOX ((int)(sizeof BOXES / sizeof BOXES[0]))
/* game areas where its catalogues are stored: start, size */
static const uint32_t ZONES[][2] = {{0x08568000u, 0x800u}, {0x0A922E00u, 0x400u}, {0x0AAE3700u, 0x400u}, {0x08FE1100u, 0x100u}};
static const uint8_t ALLOC_CODE[10] = {0x48, 0x89, 0xC8, 0x48, 0x89, 0xD1, 0x48, 0x89, 0xC2, 0xE9};
static const uint8_t LINK_CODE[12] = {0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x38, 0x48, 0x8B, 0x15};

static const uint8_t KNOWN_CODE[12] = {0x56, 0x57, 0x55, 0x53, 0x48, 0x85, 0xC9, 0x74, 0x4B, 0x44, 0x8B, 0x15};

static const uint8_t FINDSET_CODE[12] = {0x56, 0x57, 0x85, 0xD2, 0x0F, 0x84, 0x99, 0x00, 0x00, 0x00, 0x48, 0x8B};
static const uint8_t GETCLIP_CODE[16] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x28};

static const struct {
    uint32_t rva;
    uint8_t code[16];
} BOX_CODE[] = {
    {BOX_BASE_RVA, {0x41, 0x56, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x40, 0xC5, 0xF9, 0x7F, 0x74, 0x24, 0x30}},
    {BOX_OF_RVA, {0x48, 0x83, 0xEC, 0x28, 0x89, 0xCA, 0x81, 0xE2, 0xFF, 0xFF, 0x01, 0x00, 0x81, 0xFA, 0xFF, 0xFF}},
    {BOX_POS_RVA, {0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x30, 0xC5, 0xF8, 0x29, 0x74, 0x24, 0x20, 0x4C, 0x89, 0xC3}},
    {BOX_TURN_RVA, {0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x30, 0xC5, 0xF8, 0x29, 0x74, 0x24, 0x20, 0x4C, 0x89, 0xC3}},
    {OBJECT_RVA, {0x56, 0x48, 0x83, 0xEC, 0x20, 0xE8, 0x46, 0x5C, 0x7E, 0xFF, 0x48, 0x85, 0xC0, 0x74, 0x1E, 0x48}},
};

/* The three records (start, reload, end) of a reload: collection, character animation set,
 * weapon animation set, records, line of STOCK, line of MOTION_W (-1: the game's), family */
typedef struct {
    uint32_t col, set, wset, id[3];
    int empty, own, fam;
} group_t;
static const group_t GROUPS[] = {
    {0xA48722E5u, 0x687245BBu, 0x5ABDAE51u, {0xB887B50Eu, 0x3845170Du, 0x276FC3D3u}, 0, 0, 0},
    {0xA48722E5u, 0xB8595E21u, 0x5ABDAE51u, {0x48AF5793u, 0x4892C2E4u, 0xD7DB2267u}, 0, 0, 0},
    {0xA48722E5u, 0xA6369A9Au, 0x5ABDAE51u, {0x4EF43894u, 0xBE05E649u, 0x776AA182u}, 0, 0, 0},
    {0xA48722E5u, 0x5ABDAE51u, 0x5ABDAE51u, {0x6D1A6D80u, 0xDA94B412u, 0xDD61EF93u}, 0, 0, 0},
    {0x95EBD42Eu, 0x15DE15FAu, 0x9A050156u, {0x11F140A2u, 0x27FD6D6Au, 0x083DB7D9u}, 1, 2, 0},
    {0x95EBD42Eu, 0x9A050156u, 0x9A050156u, {0x08BC39D8u, 0xC6EEA952u, 0x41477913u}, 1, 2, 0},
    {0x95EBD42Eu, 0xE57D75F8u, 0x31898737u, {0xC74E768Cu, 0x5C604A0Du, 0xF55D165Eu}, 1, 2, 0},
    {0x95EBD42Eu, 0x31898737u, 0x31898737u, {0x7EA9702Fu, 0xCFBD20FDu, 0x7CEF1A5Cu}, 1, 2, 0},
    {0x3A5423ACu, 0x9A050156u, 0x9A050156u, {0x1029CFAFu, 0x0BB2BC1Au, 0xC32FCDE9u}, 1, 2, 0},
    {0x3A5423ACu, 0x31898737u, 0x31898737u, {0x34EC90F4u, 0x617F6B1Fu, 0xB9F29EF4u}, 1, 2, 0},
    {0x3A5423ACu, 0x15DE15FAu, 0x9A050156u, {0x6BB1C339u, 0xF9041CDDu, 0x471FCF1Bu}, 1, 2, 0},
    {0x3A5423ACu, 0xE57D75F8u, 0x31898737u, {0xD1764C59u, 0x5AB94AABu, 0x6284F6E6u}, 1, 2, 0},
    /* Duke 556 */
    {0xADE0EA02u, 0xFF5350CAu, 0xFF5350CAu, {0xD38A18CEu, 0xED99DF8Du, 0x540D8AD8u}, 0, 1, 1},
    {0xADE0EA02u, 0xEEE50891u, 0xFF5350CAu, {0x17B83111u, 0x8DE238CFu, 0x5AC8B0AEu}, 0, 1, 1},
    {0xADE0EA02u, 0xE28FBBDBu, 0xFF5350CAu, {0x7E74F6DEu, 0xD5551274u, 0xB5F9EEB8u}, 0, 1, 1},
    {0xADE0EA02u, 0xA3446655u, 0xFF5350CAu, {0xF07BBD79u, 0xDE6EAB47u, 0xEC43982Eu}, 0, 1, 1},
    {0x8D8564E6u, 0x9DB7F637u, 0x9DB7F637u, {0x115C79E8u, 0xEB137D24u, 0x19BCA26Fu}, 0, -1, 1},
    {0x8D8564E6u, 0xCF4FD246u, 0x9DB7F637u, {0xED69C177u, 0x86342086u, 0x5DCB22EFu}, 0, -1, 1},
    {0x8D8564E6u, 0x8D79A027u, 0x9DB7F637u, {0xBAE8E794u, 0xAB1F53CDu, 0xD9CBA228u}, 0, -1, 1},
    {0x8D8564E6u, 0x85881108u, 0x9DB7F637u, {0xAFE34B01u, 0x12BB2A6Bu, 0xF4D55603u}, 0, -1, 1},
    {0xD247C8B2u, 0x3B21B5F7u, 0x3B21B5F7u, {0xBCA4E1CAu, 0xC82C0701u, 0x98AF4298u}, 0, -1, 1},
    {0xD247C8B2u, 0x111FAC5Au, 0x3B21B5F7u, {0xC4B11F01u, 0xE7C50C6Cu, 0xCCA4B00Cu}, 0, -1, 1},
    {0xD247C8B2u, 0x71E352FBu, 0x3B21B5F7u, {0x4DD7330Fu, 0xD9BFEE22u, 0x2CA16040u}, 0, -1, 1},
    /* Vom Feuer VF-G1 */
    {0xDF9C412Eu, 0x3448FF9Fu, 0x3448FF9Fu, {0x9784FBC8u, 0xA3EEDBD9u, 0xB85D1405u}, 0, 3, 2},
    {0xDF9C412Eu, 0x7D862AA0u, 0x3448FF9Fu, {0x1846B10Du, 0x8F1F2FEEu, 0x351B8F9Cu}, 0, 3, 2},
    {0xDF9C412Eu, 0x13D615F9u, 0x13D615F9u, {0x80054B99u, 0xAAB1C65Du, 0xC4D58B87u}, 0, 3, 2},
    {0xDF9C412Eu, 0xF35E574Au, 0x13D615F9u, {0x85CA4E63u, 0xF6EB5C73u, 0xE9824558u}, 0, 3, 2},
    {0xE06D077Bu, 0xC5CF47C3u, 0xC5CF47C3u, {0x3A04094Eu, 0x5953DCBBu, 0x0BA7072Eu}, 0, -1, 2},
    {0xE06D077Bu, 0xC516E3BAu, 0xC516E3BAu, {0xC7846B61u, 0x9CE496BFu, 0x786C552Fu}, 0, -1, 2},
    {0xE06D077Bu, 0x90793B68u, 0x90793B68u, {0x8D8B2BD2u, 0x778E67B4u, 0x06854D0Au}, 0, -1, 2},
    {0xE06D077Bu, 0xB7598FB4u, 0xB7598FB4u, {0xED32999Fu, 0xCC130E50u, 0xE8300970u}, 0, -1, 2},
    /* Heathen */
    {0xBA46945Fu, 0x5E911780u, 0x5E911780u, {0x4D5076ACu, 0x871BC2AEu, 0xF1A616D3u}, 0, 4, 3},
    {0xBA46945Fu, 0x3EE37B65u, 0x5E911780u, {0xE44F5462u, 0xF6B7712Fu, 0x7CB10E72u}, 0, 4, 3},
    {0xBA46945Fu, 0x0B8D89BEu, 0x5E911780u, {0xE9C028B9u, 0x81B5483Du, 0x9023DE6Cu}, 0, 4, 3},
    {0xBA46945Fu, 0xA239DC5Cu, 0x5E911780u, {0x228F0B91u, 0xC15E20BDu, 0x8B86AEA9u}, 0, 4, 3},
    {0xD8F344B3u, 0x7E69C43Bu, 0x7E69C43Bu, {0xB02B0DB0u, 0xCBAA6FE2u, 0x699F1CE2u}, 0, -1, 3},
    {0xD8F344B3u, 0xA1DA30B5u, 0x7E69C43Bu, {0x05E6CA33u, 0x05B402FCu, 0xC148A56Au}, 0, -1, 3},
    {0xD8F344B3u, 0x93FFF64Fu, 0x7E69C43Bu, {0xDE58B087u, 0xBB0CA8DBu, 0x7E0A3F60u}, 0, -1, 3},
    {0xD8F344B3u, 0xDC189EE9u, 0x7E69C43Bu, {0x587C6421u, 0xAD3C5902u, 0x8FE6D7C3u}, 0, -1, 3},
    /* AdB FRA */
    {0x3E965ED1u, 0x20E91044u, 0x20E91044u, {0xEA58CF74u, 0x242EEFEBu, 0x20D9CE70u}, 0, 5, 4},
    {0x3E965ED1u, 0x3938A89Du, 0x20E91044u, {0x5BB7A4E1u, 0x54615E1Du, 0x7E0D2627u}, 0, 5, 4},
    {0x3E965ED1u, 0x462DDCB5u, 0x20E91044u, {0x42BE0BF5u, 0x7A666D6Du, 0x864A05FBu}, 0, 5, 4},
    {0x3E965ED1u, 0x459BB2CEu, 0x20E91044u, {0x390CEB08u, 0x53BF51A9u, 0x76A8D68Bu}, 0, 5, 4},
    {0x095B6F36u, 0xA9F4FF5Bu, 0xA9F4FF5Bu, {0xB914BC35u, 0xF73B799Du, 0xA6D524DEu}, 0, -1, 4},
    {0x095B6F36u, 0x82788C9Eu, 0xA9F4FF5Bu, {0x3950C1F9u, 0xA787528Fu, 0xF99C25B9u}, 0, -1, 4},
    {0x095B6F36u, 0x53A1DA13u, 0x53A1DA13u, {0xD2E576AAu, 0x1C4EAA73u, 0xF04254C7u}, 0, -1, 4},
    {0x095B6F36u, 0xE6E7CA17u, 0x53A1DA13u, {0x26F21B00u, 0xFCDD5B36u, 0xF1FF8274u}, 0, -1, 4},
    {0xB0F6CFEFu, 0xA9F4FF5Bu, 0xA9F4FF5Bu, {0xA9043B94u, 0xFBCCBB60u, 0xB2EA468Au}, 0, -1, 4},
    {0xB0F6CFEFu, 0x82788C9Eu, 0xA9F4FF5Bu, {0x3188058Au, 0xD10B2C75u, 0xFF640DE1u}, 0, -1, 4},
    {0xB0F6CFEFu, 0x53A1DA13u, 0x53A1DA13u, {0x1674A6A7u, 0xB36A2ECDu, 0x6C394D25u}, 0, -1, 4},
    {0xB0F6CFEFu, 0xE6E7CA17u, 0x53A1DA13u, {0xF359E9D3u, 0x55286DC1u, 0xA8EF1BE9u}, 0, -1, 4},
};
#define NG ((int)(sizeof GROUPS / sizeof GROUPS[0]))
static const uint32_t STOCK[2][3] = {{0x1CA97ACFu, 0x5DA46B68u, 0xCEE69265u},  /* partly used magazine */
                                     {0xA67AF494u, 0xC0C9CCA6u, 0xCEE69265u}}; /* empty magazine */
static const uint32_t STOCK_W[2][3] = {{0x1EBC11F5u, 0x4FEDC1A6u, 0x3D26DFC7u},
                                       {0x65AFECDCu, 0xA245A09Bu, 0x3D26DFC7u}};
static const uint32_t MOTION[KINDS][3] = {{0, 0, 0},
                                      {0x23A778AEu, 0xA617810Cu, 0x47FE15F9u},  /* 75 */
                                      {0xF4C9BB9Bu, 0xFE48D0F1u, 0x3649C106u},  /* 150 */
                                      {0xCF3AD032u, 0xF16B0399u, 0xF9F8148Eu},  /* U */
                                      {0, 0, 0},                                /* Duke, wide magazine: the game's animations */
                                      {0x72325756u, 0xBE37E029u, 0x373A3398u},  /* Duke, drum */
                                      {0x5FA60281u, 0x312BFE9Au, 0x9C75D000u},  /* Duke, double drum */
                                      {0, 0, 0},                                /* VF-G1, wide magazine: the game's animations */
                                      {0xE0FA9E1Cu, 0x96C2EC45u, 0x7594050Fu},  /* VF-G1, drum */
                                      {0x978BFF08u, 0xA014E542u, 0x4055F894u},  /* VF-G1, double drum */
                                      {0, 0, 0},                                /* Heathen, wide magazine: the game's animations */
                                      {0xFFAC8629u, 0x8AFFE6E4u, 0x9ABA44AEu},  /* Heathen, drum */
                                      {0, 0, 0},                                /* Heathen, double drum: dropped */
                                      {0, 0, 0},                                /* FRA, wide magazine: the game's animations */
                                      {0x33117434u, 0x1E2A7712u, 0x4ADC8C9Au},  /* FRA, drum */
                                      {0x1FB1B2D4u, 0x46726AAFu, 0x4FA413D0u}}; /* FRA, double drum */
/* animation of the weapon itself: the game's "one magazine at a time" variant */
static const uint32_t MOTION_W[6][2] = {{0x1A02D539u, 0xF9735431u}, {0xBC94615Du, 0x5485E7B8u}, {0x1EBC11F5u, 0x4FEDC1A6u}, {0xBBA472EFu, 0xBBC62A0Fu}, {0x4EC5B5CDu, 0x8CCE94C7u}, {0x59ED8BBDu, 0xB459307Du}};

static const vise_host_api_v1 *g_host;
static vise_handle_t g_said_main, g_said_option;
static int g_has_main, g_has_option;
static int g_hooks, g_kind, g_quiet = 1 << 20, g_beat, g_slow, g_placed, g_shown, g_clips_ok;
typedef struct {
    uint64_t at; /* the "name" line added to a magazine's record */
    int kind;
} hook_t;
static hook_t g_lines[MAX_MAGS];
static int g_line_n;
static int g_opt_motion = 1, g_choice[KINDS] = {0, 1, 2, 0, 0, 1, 2, 0, 2, 2, 0, 2, 2, 0, 1, 2}, g_front = 2, g_short[3] = {0, 2, 3}; /* the script can change them */
static int g_hand[KINDS] = {0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1}; /* Duke, VF-G1 and FRA, front hand: line of FORWARD */
static int g_boxes_ok, g_wait, g_told_front = -1, g_told_box, g_told_list;
static uint32_t g_moved; /* the weapon whose boxes are moved forward */
static vise_handle_t g_tick;
static uint64_t g_base, g_blob, g_done_cat, g_seen_cat, g_said_at, g_bad_cat, g_bad_list;
static int g_off, g_logs, g_tries, g_stable, g_ready, g_frames, g_late;
static uint32_t g_done_index;
static uint32_t g_ig, g_is, g_gg, g_gs; /* how far the pass over the inventories has got */
static uint64_t g_core;
static int g_age = 1 << 30, g_repaired, g_added;

static void say(const char *text)
{
    const vise_str_view_t v = {text, strlen(text)};
    if (g_logs++ < 60)
        g_host->log(g_host->ctx, VISE_LOG_INFO, v);
}

static int peek(uint64_t at, void *out, size_t n)
{
    SIZE_T got = 0;
    if (at < 0x10000u || at > 0x7FFFFFFEFFFFull)
        return 0;
    return ReadProcessMemory(GetCurrentProcess(), (const void *)(uintptr_t)at, out, n, &got) && got == n;
}

/* WriteProcessMemory stops every core on each call (about 2 ms): what it calls is called directly instead */
#ifndef TAMB_TEST
typedef LONG(NTAPI *write_t)(HANDLE, PVOID, const void *, SIZE_T, SIZE_T *);
static write_t g_write;
#endif

static int poke(uint64_t at, const void *in, size_t n)
{
    SIZE_T got = 0;
    if (at < 0x10000u || at > 0x7FFFFFFEFFFFull)
        return 0;
#ifndef TAMB_TEST
    if (g_write && g_write(GetCurrentProcess(), (void *)(uintptr_t)at, in, n, &got) >= 0 && got == n)
        return 1;
    got = 0;
#endif
    return WriteProcessMemory(GetCurrentProcess(), (void *)(uintptr_t)at, in, n, &got) && got == n;
}

static uint64_t ptr(uint64_t at)
{
    uint64_t v = 0;
    return peek(at, &v, 8) ? v : 0;
}

static uint32_t word(uint64_t at)
{
    uint32_t v = 0;
    return peek(at, &v, 4) ? v : 0;
}

static void put64(uint8_t *b, size_t at, uint64_t v) { memcpy(b + at, &v, 8); }
static void put32(uint8_t *b, size_t at, uint32_t v) { memcpy(b + at, &v, 4); }
static uint64_t get64(const uint8_t *b, size_t at) { uint64_t v; memcpy(&v, b + at, 8); return v; }
static uint32_t get32(const uint8_t *b, size_t at) { uint32_t v; memcpy(&v, b + at, 4); return v; }

static uint64_t game_base(void)
{
    vise_native_ctx_v1 call;
    memset(&call, 0, sizeof call);
    call.size = (uint32_t)sizeof call;
    if (g_host->invoke_native(g_host->ctx, GAME_IMAGE_BASE, &call) != VISE_OK || call.return_count < 1u)
        return 0;
    return call.returns[0];
}

/* Memory taken from the game. Must fall inside the range its lists can address. */
static uint64_t take(size_t n)
{
#ifdef TAMB_TEST
    const uint64_t p = test_alloc(n);
#else
    const uint64_t p = (uint64_t)(uintptr_t)((void *(*)(uint64_t, uint64_t))(uintptr_t)(g_base + ALLOC_RVA))(16, n);
#endif
    return p > g_blob && p - g_blob + n < 0xFFFFFFFFull ? p : 0;
}

static uint64_t store(const void *data, size_t n)
{
    const uint64_t p = take(n);
    return p && poke(p, data, n) ? p : 0;
}

static uint64_t copy(uint64_t from, size_t n)
{
    uint8_t b[512];
    return n <= sizeof b && peek(from, b, n) ? store(b, n) : 0;
}

static uint64_t row_key(uint64_t row, int wide) { return wide ? ptr(row + 0x20) : word(row + 0x20); }

/* Catalogue entry by its code, by binary search like the game */
static uint64_t find(uint64_t cat, uint64_t key, int wide, uint32_t *index)
{
    const uint64_t list = ptr(cat + 0x18);
    int64_t lo = 0, hi = (int64_t)word(cat + 0x14) - 1;
    while (lo <= hi) {
        const int64_t mid = (lo + hi) / 2;
        const uint32_t off = word(list + (uint64_t)mid * 4);
        const uint64_t row = g_blob + off, k = off ? row_key(row, wide) : 0;
        if (!off)
            return 0;
        if (k == key) {
            if (index)
                *index = (uint32_t)mid;
            return row;
        }
        if (k < key)
            lo = mid + 1;
        else
            hi = mid - 1;
    }
    return 0;
}

static int ready(uint64_t cat)
{
    const uint32_t cap = word(cat + 0x10), n = word(cat + 0x14);
    uint8_t flags[4];
    return cat && n > 0 && n <= cap && n < 20000 && ptr(cat + 0x18) && peek(cat + 0x20, flags, 4) && flags[0] == 1 &&
           flags[1] == 0;
}

/* New list = the old one + the added entries, in sorted order. The old one is left alone. */
static int publish(uint64_t cat, const uint64_t *rows, int count, int wide)
{
    static uint32_t buf[20000 + MAX_MAGS];
    const uint32_t n = word(cat + 0x14);
    const uint64_t list = ptr(cat + 0x18);
    uint32_t total = n, cap, i;
    uint64_t fresh;
    int k;
    if (!count)
        return 1;
    if (!n || n > 20000 || !peek(list, buf, n * 4u))
        return 0;
    for (k = 0; k < count; k++) {
        const uint64_t key = row_key(rows[k], wide);
        uint32_t lo = 0, hi = total;
        while (lo < hi) {
            const uint32_t mid = (lo + hi) / 2;
            if (row_key(g_blob + buf[mid], wide) < key)
                lo = mid + 1;
            else
                hi = mid;
        }
        memmove(buf + lo + 1, buf + lo, (total - lo) * 4u);
        buf[lo] = (uint32_t)(rows[k] - g_blob);
        total++;
    }
    for (i = 1; i < total; i++)
        if (row_key(g_blob + buf[i - 1], wide) >= row_key(g_blob + buf[i], wide))
            return 0;
    cap = word(cat + 0x10) > total ? word(cat + 0x10) : total;
    fresh = take(cap * 4u);
    /* the list first, then the count: the game never reads past the end at any time */
    return fresh && poke(fresh, buf, total * 4u) && poke(cat + 0x18, &fresh, 8) && poke(cat + 0x10, &cap, 4) &&
           poke(cat + 0x14, &total, 4);
}

/* "Name" attribute of a part: a given bone name instead of the one the game planned */
static uint64_t name_line(uint32_t name, uint32_t bone)
{
    uint8_t a[0x28];
    memset(a, 0, sizeof a);
    put64(a, 0, g_base + NAME_VT);
    put32(a, 8, name);
    put32(a, 12, CONTEXT);
    put32(a, 0x20, bone);
    return store(a, sizeof a);
}

/* Record of the part: a copy with the new capacity. Returns the entry, ready to be added. */
static uint64_t make_piece(const mag_t *d, uint64_t cat)
{
    uint8_t row[0x50], data[0x40], line[0x28];
    uint64_t lines[10], src = find(cat, d->from, 0, NULL);
    uint32_t n, i, found = 0, v;
    if (!src || !peek(src, row, sizeof row) || get64(row, 0) != g_base + PIECE_VT || get32(row, 0x28) > 16 ||
        get32(row, 0x38) > 64 || !peek(get64(row, 0x10), data, sizeof data) || get32(data, 8) != d->from)
        return 0;
    n = get32(data, 0x14);
    if (!n || n > 8 || get32(data, 0x34) > 16 || !peek(get64(data, 0x18), lines, n * 8u))
        return 0;
    for (i = 0; i < n; i++) {
        if (!peek(lines[i], line, sizeof line))
            return 0;
        if (get64(line, 8) == CLIP_SIZE) {
            v = get32(line, 0x20);
            if (v != d->was && v != d->size)
                return 0;
            put32(line, 0x20, d->size);
            found++;
        }
        if (!(lines[i] = store(line, sizeof line)))
            return 0;
    }
    if (found != 1)
        return 0;
    if (g_hooks >> d->motion & 1) { /* its attach bone on the back */
        if (!(lines[n] = name_line(ATTR_BACK, BONES[g_choice[d->motion]])))
            return 0;
        if (g_line_n < MAX_MAGS) {
            g_lines[g_line_n].at = lines[n];
            g_lines[g_line_n++].kind = d->motion;
        }
        n++;
    }
    put32(data, 8, d->piece);
    put32(data, 0x10, n);
    put32(data, 0x14, n);
    put64(data, 0x18, store(lines, n * 8u));
    if (get32(data, 0x34)) {
        put32(data, 0x30, get32(data, 0x34));
        put64(data, 0x38, copy(get64(data, 0x38), get32(data, 0x34) * 4u));
        if (!get64(data, 0x38))
            return 0;
    }
    if (get32(row, 0x2C) && get32(row, 0x2C) <= 16) {
        put64(row, 0x30, copy(get64(row, 0x30), get32(row, 0x2C) * 8u));
        put32(row, 0x28, get32(row, 0x2C));
        if (!get64(row, 0x30))
            return 0;
    }
    if (get32(row, 0x3C) && get32(row, 0x3C) <= 64) {
        put64(row, 0x40, copy(get64(row, 0x40), get32(row, 0x3C) * 2u));
        put32(row, 0x38, get32(row, 0x3C));
        if (!get64(row, 0x40))
            return 0;
    }
    put32(row, 0x20, d->piece);
    put64(row, 0x10, store(data, sizeof data));
    return get64(data, 0x18) && get64(row, 0x10) ? store(row, sizeof row) : 0;
}

static uint64_t make_model(const mag_t *d, uint64_t cat)
{
    uint8_t row[0x30], data[0x120], part[0x38], bytes[3][0x10];
    uint64_t src = find(cat, d->from_model, 1, NULL), files[3];
    uint32_t i, seen = 0;
    if (!src || !peek(src, row, sizeof row) || get64(row, 0) != g_base + MODEL_VT ||
        !peek(get64(row, 0x10), data, sizeof data) || get64(data, 8) != d->from_model || get32(data, 0x10) != 1 ||
        get32(data, 0x3C) != 3 || get32(data, 0x4C) != 3 || !peek(get64(data, 0x18), part, sizeof part) ||
        get32(part, 0x2C) != 3 || !peek(get64(data, 0x50), bytes, sizeof bytes))
        return 0;
    /* the list of the three 3D files, the last one being the one the game looks for */
    if (!peek(get64(part, 0x30), files, sizeof files))
        return 0;
    for (i = 0; i < 3; i++) {
        uint32_t k = 0;
        while (k < 3 && files[i] != d->from_files[k])
            k++;
        if (k == 3)
            return 0;
        files[i] = d->files[k];
    }
    if (files[2] != d->model)
        return 0;
    /* the drum's textures, instead of those of the copied magazine */
    for (i = 8; i <= 0x20; i += 8) {
        uint32_t k;
        for (k = 0; k < 3; k++)
            if (get64(part, i) == d->from_tex[k]) {
                put64(part, i, d->tex[k]);
                seen |= 1u << k;
                break;
            }
    }
    if (seen != 7)
        say("ak-tambours: textures du modele d'origine differentes de celles attendues");
    put64(part, 0x30, store(files, sizeof files));
    put64(data, 0x18, store(part, sizeof part));
    put64(data, 0x40, copy(get64(data, 0x40), 3));
    for (i = 0; i < 3; i++) {
        const uint32_t n = get32(bytes[i], 4);
        if (!n || n > 16)
            return 0;
        put64(bytes[i], 8, copy(get64(bytes[i], 8), n));
        if (!get64(bytes[i], 8))
            return 0;
    }
    put64(data, 0x50, store(bytes, sizeof bytes));
    put64(data, 8, d->model);
    memcpy(data + 0x60, d->lo, 12);
    memcpy(data + 0x70, d->hi, 12);
    put64(row, 0x20, d->model);
    put64(row, 0x10, store(data, sizeof data));
    return get64(part, 0x30) && get64(data, 0x18) && get64(data, 0x40) && get64(data, 0x50) && get64(row, 0x10)
               ? store(row, sizeof row) : 0;
}

static uint64_t make_look(const mag_t *d, uint64_t cat)
{
    uint8_t row[0x40], data[0x78];
    uint64_t src = find(cat, d->from_look, 0, NULL);
    uint32_t i, k;
    if (!src || !peek(src, row, sizeof row) || get64(row, 0) != g_base + LOOK_VT ||
        !peek(get64(row, 0x10), data, sizeof data) || get32(data, 8) != d->from_look ||
        get64(data, 0x10) != d->from_model || get64(data, 0x60) || get64(data, 0x70))
        return 0;
    put32(data, 8, d->look);
    put64(data, 0x10, d->model);
    put32(data, 0x18, d->name32);
    /* AdB FRA: the look forces the textures of the copied magazine, which win over the model's */
    for (i = 0; i < 4; i++) {
        const uint64_t t = get64(data, 0x20 + i * 8);
        for (k = 0; t && k < 3; k++)
            if (t == d->from_tex[k]) {
                put64(data, 0x20 + i * 8, d->tex[k]);
                break;
            }
        if (t && k == 3)
            say("ak-tambours: texture inattendue dans l'apparence du chargeur copie");
    }
    put32(row, 0x20, d->look);
    put64(row, 0x28, 0);
    put32(row, 0x30, 0);
    put64(row, 0x10, store(data, sizeof data));
    return get64(row, 0x10) ? store(row, sizeof row) : 0;
}

/* "Magazine" drawer of a weapon: its assembly is looked up in the catalogues of the area */
static uint64_t find_slot(uint64_t assembly)
{
    uint32_t z, rva, i, k;
    for (z = 0; z < sizeof ZONES / sizeof ZONES[0]; z++)
    for (rva = 0; rva < ZONES[z][1]; rva += 8) {
        const uint64_t cat = ptr(g_base + ZONES[z][0] + rva), list = ready(cat) ? ptr(cat + 0x18) : 0;
        const uint32_t n = list ? word(cat + 0x14) : 0;
        if (!n || n > 1000)
            continue;
        for (i = 0; i < n; i++) {
            const uint32_t off = word(list + i * 4u);
            const uint64_t data = off ? ptr(g_blob + off + 0x10) : 0;
            uint64_t slots;
            uint32_t count;
            if (!data || ptr(data) != g_base + ASSEMBLY_VT)
                continue;
            if (ptr(data + 8) != assembly)
                continue;
            slots = ptr(data + 0x38);
            count = word(data + 0x34);
            for (k = 0; k < count && k < 64; k++)
                if (word(slots + k * 0x18u) == SLOT_MAGAZINE)
                    return slots + k * 0x18u;
        }
    }
    return 0;
}

static int link_look(uint64_t row, uint64_t model)
{
    uint64_t known;
    uint32_t number;
#ifdef TAMB_TEST
    test_link(row);
#else
    ((uint8_t(*)(uint64_t))(uintptr_t)(g_base + LINK_RVA))(row);
#endif
    if (!ptr(row + 0x28))
        return 0;
    if (word(row + 0x30))
        return 1;
    /* Save loaded again: the model is still registered, the game does not give its number again. It is taken back. */
#ifdef TAMB_TEST
    known = test_known(model);
#else
    known = ((uint64_t(*)(uint64_t, uint64_t, uint64_t))(uintptr_t)(g_base + KNOWN_RVA))(model, 0, 0);
#endif
    number = known && ptr(known + 0x60) == model ? word(known + 0x5C) : 0;
    return number && (number & 0x3FFFFFu) != 0x3FFFFFu && poke(row + 0x30, &number, 4);
}

/* Does the game really have, on a part of this weapon, a "name" attribute like the ones to be added? */
static int name_class(uint64_t pieces, uint64_t wdata)
{
    const uint32_t n = word(wdata + 0x54);
    const uint64_t list = ptr(wdata + 0x58);
    uint32_t i, k;
    for (i = 0; i < n && i < 1024; i++) {
        const uint64_t row = find(pieces, word(list + i * 4u), 0, NULL), data = row ? ptr(row + 0x10) : 0;
        const uint64_t lines = data ? ptr(data + 0x18) : 0;
        const uint32_t count = lines ? word(data + 0x14) : 0;
        for (k = 0; k < count && k < 16; k++) {
            uint8_t a[0x28];
            if (peek(ptr(lines + k * 8u), a, sizeof a) && get64(a, 0) == g_base + NAME_VT && get32(a, 12) == CONTEXT &&
                a[0x10] == 0 && get32(a, 0x20))
                return 1;
        }
    }
    return 0;
}

#ifndef TAMB_TEST
/* Do the models of this kind of magazine, in mods\\stream, all have their added bones? Read once per start. */
static int has_bones(int kind)
{
    static const char *const FOLDERS[KINDS] = {"", "tambours_75", "ak_double_150", "ak_long_75", "", "chargeurs_duke", "chargeurs_duke",
                                               "", "chargeurs_vfg1", "chargeurs_vfg1", "", "chargeurs_heathen", "chargeurs_heathen", "", "chargeurs_fra", "chargeurs_fra"};
    static const char *const FILES[KINDS][2] = {{"", ""}, {"75", "76"}, {"79", "80"}, {"77", "78"}, {"", ""}, {"75a", "75b"}, {"15a", "15b"},
                                                {"", ""}, {"76a", "76b"}, {"16a", "16b"},
                                                {"", ""}, {"77a", "77b"}, {"", ""},
                                                {"", ""}, {"65", "66"}, {"95", "96"}};
    static const char *const SIZES[3] = {".zft", "_mid.zft", "_hi.zft"};
    static uint32_t head[0x4000];
    static int known[KINDS] = {-1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1};
    wchar_t path[600];
    HMODULE me = NULL;
    DWORD n, got;
    int f, k;
    if (kind < 1 || kind >= KINDS || !CHOICES[kind])
        return 0;
    if (known[kind] >= 0)
        return known[kind];
    known[kind] = 0;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            (LPCWSTR)(uintptr_t)&has_bones, &me))
        return 0;
    n = GetModuleFileNameW(me, path, 400);
    if (!n || n >= 400)
        return 0;
    for (k = 0; k < 2; k++) { /* ...\\LAUNCHER\\plugins\\ak_tambours.asi -> ...\\LAUNCHER\\ */
        if (k)
            n--;
        while (n && path[n - 1] != L'\\')
            n--;
        if (n < 3)
            return 0;
    }
    for (f = 0; f < 6; f++) {
        const char *part[5] = {"mods\\stream\\", FOLDERS[kind], kind > 12 ? "\\w_ar_adb_01_mag_" : kind > 3 ? "\\w_at_ar_mag_" : "\\w_ar_kozlov_01_mag_", FILES[kind][f / 3], SIZES[f % 3]};
        DWORD at = n, i, size;
        uint32_t seen = 0;
        HANDLE h;
        for (k = 0; k < 5; k++) {
            const char *c = part[k];
            while (*c)
                path[at++] = (wchar_t)*c++;
        }
        path[at] = 0;
        h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, 0, NULL);
        if (h == INVALID_HANDLE_VALUE)
            return 0;
        got = 0;
        if (!ReadFile(h, head, sizeof head, &got, NULL))
            got = 0;
        CloseHandle(h);
        size = got >= 16 ? (head[2] & 0x7FFFFFF0u) + 16 : 0;
        for (i = 4; i < got / 4 && i < size / 4; i++)
            for (k = 1; k < 4; k++)
                if (head[i] == BONES[k])
                    seen |= 1u << k;
        if (seen != (2u << CHOICES[kind]) - 2u)
            return 0;
    }
    return known[kind] = 1;
}
#endif

/* "On the back" attach point: the bone is the game's, unless an attached part names another one */
static void hook_back(int on)
{
    static int told;
    const uint64_t cat = ptr(g_base + HOOKS_RVA);
    const uint64_t row = ready(cat) ? find(cat, HOOK_BACK, 0, NULL) : 0, data = row ? ptr(row + 0x10) : 0;
    const uint32_t want = on ? ATTR_BACK : 0;
    uint32_t have;
    if (!data)
        return;
    have = word(data + 0x10);
    if (word(data + 8) != HOOK_BACK || word(data + 0xC) != BONE_HOLSTER || (have != 0 && have != ATTR_BACK)) {
        if (!told++)
            say("ak-tambours: accroche dans le dos differente de celle attendue, laissee comme elle est");
        return;
    }
    if (have != want && poke(data + 0x10, &want, 4) && !told++)
        say("ak-tambours: accroche dans le dos en place");
}

/* Sorted game array: elements of "step" bytes, code first */
static uint64_t sorted(uint64_t list, uint32_t n, uint32_t step, uint32_t key)
{
    uint32_t lo = 0, hi = n;
    while (list && lo < hi) {
        const uint32_t mid = (lo + hi) / 2, k = word(list + (uint64_t)mid * step);
        if (k == key)
            return list + (uint64_t)mid * step;
        if (k < key)
            lo = mid + 1;
        else
            hi = mid;
    }
    return 0;
}

static uint32_t half(uint64_t at)
{
    uint16_t v = 0;
    return peek(at, &v, 2) ? v : 0;
}

/* Is the animation in memory? Answered by the game itself. */
static int clip_there(uint32_t set, uint32_t clip)
{
#ifdef TAMB_TEST
    return test_clip(set, clip);
#else
    uint64_t found = 0;
    if (!g_clips_ok || !ptr(g_base + SETS_RVA))
        return 0;
    ((void (*)(uint64_t *, uint32_t))(uintptr_t)(g_base + FINDSET_RVA))(&found, set);
    return found && ((uint64_t(*)(uint64_t, const uint32_t *))(uintptr_t)(g_base + GETCLIP_RVA))(found, &clip) != 0;
#endif
}

/* The three records of a reload point to the wanted animations (0: the game's). Returns 1 if they are ours. */
static int gesture(const group_t *g, int kind)
{
    const uint64_t reg = ptr(g_base + GESTURES_RVA);
    const uint64_t col = ptr(sorted(ptr(reg + 0x128), half(reg + 0x130), 16, g->col) + 8);
    const uint64_t list = ptr(col + 0x100);
    const uint32_t n = half(col + 0x108);
    uint64_t at[3];
    uint32_t now[3][4];
    int i, k;
    if (!reg || !col)
        return 0;
    if (kind && family(kind) != g->fam)
        kind = 0;
    for (i = 0; i < 3; i++) {
        int clip, wclip;
        at[i] = sorted(list, n, 0x58, g->id[i]);
        if (!at[i] || !peek(at[i] + 8 + 0x10, now[i], 16) || now[i][0] != g->set || (i < 2 && now[i][2] != g->wset))
            return 0;
        clip = now[i][1] == STOCK[g->empty][i];
        for (k = 1; k < KINDS; k++)
            clip |= MOTION[k][i] && family(k) == g->fam && now[i][1] == MOTION[k][i];
        wclip = now[i][3] == STOCK_W[g->empty][i] || (i < 2 && g->own >= 0 && now[i][3] == MOTION_W[g->own][i]);
        if (!clip || !wclip)
            return 0; /* record already changed by something else: leave it alone */
    }
    for (i = 0; kind && i < 3; i++)
        if (!clip_there(g->set, MOTION[kind][i]) || (i < 2 && g->own >= 0 && !clip_there(g->wset, MOTION_W[g->own][i])))
            kind = 0;
    for (i = 0; i < 3; i++) {
        const uint32_t clip = kind ? MOTION[kind][i] : STOCK[g->empty][i];
        const uint32_t wclip = kind && i < 2 && g->own >= 0 ? MOTION_W[g->own][i] : STOCK_W[g->empty][i];
        if ((now[i][1] != clip && !poke(at[i] + 8 + 0x14, &clip, 4)) || (now[i][3] != wclip && !poke(at[i] + 8 + 0x1C, &wclip, 4)))
            return 0;
    }
    return kind != 0;
}

/* A few times per second: animations and attach point */
static void extras(void)
{
    int i, kind;
    if (g_quiet < 1 << 20)
        g_quiet++;
    if (++g_beat < 10)
        return;
    g_beat = 0;
    /* the script has gone silent (menu, loading, script removed): back to the game's animations */
    kind = g_ready && g_opt_motion && g_quiet < 150 && MOTION[g_kind][0] ? g_kind : 0; /* no animation of ours (wide magazines): the game's */
    if (kind || g_placed) {
        g_placed = 0;
        for (i = 0; i < NG; i++)
            g_placed += gesture(&GROUPS[i], kind);
        kind = g_placed ? kind * 100 + g_placed : 0;
        if (kind != g_shown) {
            char text[] = "ak-tambours: gestes de rechargement 00 : 00 series";
            text[36] = (char)('0' + kind / 1000), text[37] = (char)('0' + kind / 100 % 10);
            text[41] = (char)('0' + g_placed / 10), text[42] = (char)('0' + g_placed % 10);
            say(text);
            g_shown = kind;
        }
    }
    if (g_ready && ++g_slow >= 12) {
        g_slow = 0;
        hook_back(g_hooks != 0);
    }
}

#ifndef TAMB_TEST
static uint64_t object_of(const uint64_t *h) { return ((uint64_t(*)(const uint64_t *))(uintptr_t)(g_base + OBJECT_RVA))(h); }
static uint64_t boxes_of(uint32_t id) { return ((uint64_t(*)(uint32_t))(uintptr_t)(g_base + BOX_OF_RVA))(id); }
static uint64_t box_base(uint64_t boxes, uint32_t name)
{
    return ((uint64_t(*)(uint64_t, uint32_t))(uintptr_t)(g_base + BOX_BASE_RVA))(boxes, name);
}
static int box_place(uint32_t id, uint32_t name, const float *at) /* "at": aligned on 16 bytes */
{
    return ((uint8_t(*)(uint32_t, uint32_t, const float *))(uintptr_t)(g_base + BOX_POS_RVA))(id, name, at) != 0;
}
static int box_turn(uint32_t id, uint32_t name, const float *at) /* "at": aligned on 16 bytes */
{
    return ((uint8_t(*)(uint32_t, uint32_t, const float *))(uintptr_t)(g_base + BOX_TURN_RVA))(id, name, at) != 0;
}
#endif

/* Game command that returns a 16-byte handle. 0 if empty. */
static int identify(uint64_t native, const uint64_t *in, uint32_t n, uint64_t *out)
{
    vise_native_ctx_v1 call;
    memset(&call, 0, sizeof call);
    call.size = (uint32_t)sizeof call;
    call.arg_count = n;
    if (n)
        memcpy(call.args, in, n * 8u);
    if (g_host->invoke_native(g_host->ctx, native, &call) != VISE_OK || call.return_count < 2u)
        return 0;
    out[0] = call.returns[0], out[1] = call.returns[1];
    return out[0] != 0;
}

/* Number of the weapon held by the player, 0 if there is none */
static uint32_t gun_in_hand(void)
{
    uint64_t h[3] = {0, 0, 0}, gun[2] = {0, 0}, o;
    if (!identify(PED_NATIVE, NULL, 0, h) || !identify(WEAPON_NATIVE, h, 3, gun) || !(o = object_of(gun)))
        return 0;
    return word(o + 0x9C);
}

/* Kind of the added magazine attached to this weapon, 0 otherwise. Its boxes give the model of each part. */
/* Is a foregrip attached? Then the hand holds it by itself: nothing is moved */
static const uint64_t GRIPS[] = {0xFD15F6D15481C907ull, 0xBFD9C13CD77036B2ull, 0xA74ECF99A94947BEull, 0x170FFA4053F2C32Cull}; /* straight 1 and 2, angled 1 and 2 */
static int gripped(uint64_t boxes)
{
    static uint8_t rows[64 * 0x28];
    const uint32_t n = word(boxes + 0x9C);
    uint32_t i, k;
    if (!n || n > 64 || !peek(ptr(boxes + 0xA0), rows, n * 0x28u))
        return 0;
    for (i = 0; i < n; i++)
        for (k = 0; k < sizeof GRIPS / sizeof GRIPS[0]; k++)
            if (get64(rows, i * 0x28u) == GRIPS[k])
                return 1;
    return 0;
}

static int wears(uint64_t boxes)
{
    static uint8_t rows[64 * 0x28];
    const uint32_t n = word(boxes + 0x9C);
    uint32_t i;
    int k;
    if (!n || n > 64 || !peek(ptr(boxes + 0xA0), rows, n * 0x28u))
        return 0;
    for (i = 0; i < n; i++)
        for (k = 0; k < N; k++)
            if (get64(rows, i * 0x28u) == MAGS[k].model)
                return MAGS[k].motion;
    /* the script says it is there, but no part carries its name: trust it, and log the names once */
    if ((g_kind != 2 && !g_hand[g_kind]) || g_quiet > 150)
        return 0;
    for (i = 0; i < n && !g_told_list; i++) {
        char text[] = "ak-tambours: piece 0000000000000000";
        const uint64_t v = get64(rows, i * 0x28u);
        for (k = 0; k < 16; k++)
            text[19 + k] = "0123456789ABCDEF"[v >> (60 - 4 * k) & 15];
        say(text);
    }
    g_told_list = 1;
    return g_kind;
}

static void tell_number(char *at, float v) /* tenths of a millimetre or thousandths, on 5 characters */
{
    int n = (int)(v < 0 ? -v + 0.5f : v + 0.5f), i;
    at[0] = v < 0 ? '-' : '+';
    for (i = 4; i > 0; i--, n /= 10)
        at[i] = (char)('0' + n % 10);
}

/* Hind handguard: its box is against the magazine, 8.4 cm behind its bone */
static int is_short(const float *b) { return b[4] < -0.03f && b[4] > -0.1f && b[5] > -0.08f && b[5] < 0.08f && b[6] > -0.08f && b[6] < 0.08f; }

static int short_guard(uint64_t boxes)
{
    float b[8];
    const uint64_t base = box_base(boxes, BOXES[0]);
    return base && peek(base, b, sizeof b) && is_short(b);
}

/* Boxes of this weapon moved forward by "by" metres along the barrel (the axis of each box), 0: the game's */
static int move_boxes(uint32_t id, uint64_t boxes, float by)
{
    int i, done = 0;
    for (i = 0; i < NBOX; i++) {
        float b[8]; /* rotation x y z w, position x y z */
        float at[4] __attribute__((aligned(16)));
        const uint64_t base = box_base(boxes, BOXES[i]);
        if (!base || !peek(base, b, sizeof b))
            continue;
        if (is_short(b)) {
            /* the box is tilted like the back of the handguard; further on it is straight, and so is the hand */
            float turn[4] __attribute__((aligned(16))) = {b[0], b[1], b[2], b[3]};
            if (by > 0.f && b[4] < -0.06f)
                turn[0] = turn[1] = turn[2] = -0.5f, turn[3] = 0.5f;
            at[0] = b[4] + by, at[1] = b[5], at[2] = b[6], at[3] = 0.f;
            done += box_turn(id, BOXES[i], turn) && box_place(id, BOXES[i], at);
            continue;
        }
        /* handguard where the hand rests somewhere unusual (built-in grip): leave it alone */
        if (b[4] < -0.03f || b[4] > 0.03f || b[5] < -0.08f || b[5] > 0.08f || b[6] < -0.08f || b[6] > 0.08f)
            continue;
        at[0] = b[4] + by * 2.f * (b[0] * b[1] - b[2] * b[3]);
        at[1] = b[5] + by * (1.f - 2.f * (b[0] * b[0] + b[2] * b[2]));
        at[2] = b[6] + by * 2.f * (b[1] * b[2] + b[0] * b[3]);
        at[3] = 0.f;
        done += box_place(id, BOXES[i], at);
        if (!i && !g_told_box++) {
            char text[] = "ak-tambours: boite os 00000000 place +0000 +0000 +0000 sens +0000 +0000 +0000 +0000";
            const uint32_t bone = word(base + 0x34);
            int k;
            for (k = 0; k < 8; k++)
                text[22 + k] = "0123456789ABCDEF"[bone >> (28 - 4 * k) & 15];
            for (k = 0; k < 3; k++)
                tell_number(text + 37 + 6 * k, b[4 + k] * 10000.f);
            for (k = 0; k < 4; k++)
                tell_number(text + 60 + 6 * k, b[k] * 1000.f);
            say(text);
        }
    }
    return done;
}

/* Every frame: front hand of the double drum */
static void front_hand(void)
{
    const int any = g_ready && (g_front || g_short[1] || g_short[2] || g_hand[5] || g_hand[6] || g_hand[8] || g_hand[9] || g_hand[14] || g_hand[15]);
    int place = 0, tight = 0;
    uint32_t id;
    uint64_t boxes;
    int on;
    if (!g_boxes_ok || (!any && !g_moved) || (!g_moved && ++g_wait < 4))
        return;
    g_wait = 0;
    id = gun_in_hand();
    boxes = id ? boxes_of(id) : 0;
    if (any && boxes) {
        const int kind = wears(boxes);
        tight = kind < 4 && short_guard(boxes);
        place = kind > 3 ? g_hand[kind] : kind == 2 ? (tight ? g_short[2] : g_front) : kind == 1 && tight ? g_short[1] : 0;
    }
    if (place && gripped(boxes))
        place = 0;
    on = place > 0;
    if (g_moved && (!on || id != g_moved)) { /* weapon holstered, magazine changed or setting at 0: like the game */
        const uint64_t old = boxes_of(g_moved);
        if (old)
            move_boxes(g_moved, old, 0.f);
        g_moved = 0;
        g_told_front = -1;
    }
    if (on) {
        const int n = move_boxes(id, boxes, tight ? ON_HIND[place] : FORWARD[place]);
        g_moved = n ? id : 0;
        if (place + 10 * tight != g_told_front) {
            char text[] = "ak-tambours: main avant 0, boites 0";
            text[24] = (char)('0' + place), text[34] = (char)('0' + n);
            say(text);
            g_told_front = place + 10 * tight;
        }
    }
}

static size_t plain(vise_str_view_t json, char *text, size_t size)
{
    size_t i, n = 0;
    for (i = 0; i < json.len && n + 1 < size; i++)
        if (json.data[i] != '"')
            text[n++] = json.data[i];
    text[n] = 0;
    return n;
}

/* The script says which magazine is on the AK in hand (its code, 0 otherwise) */
static void VISE_CALL on_main(void *user, vise_str_view_t name, vise_str_view_t json)
{
    char text[24];
    uint32_t code = 0;
    size_t i, n = plain(json, text, sizeof text);
    int k;
    (void)user, (void)name;
    if (!n || n > 8)
        return;
    for (i = 0; i < n; i++) {
        const char c = text[i];
        if (!((c >= '0' && c <= '9') || (c >= 'A' && c <= 'F')))
            return;
        code = code << 4 | (uint32_t)(c <= '9' ? c - '0' : c - 'A' + 10);
    }
    g_quiet = 0;
    g_kind = 0;
    for (k = 0; k < N; k++)
        if (MAGS[k].piece == code)
            g_kind = MAGS[k].motion;
}

/* Script settings: "gestes=1" or 0; "dos75=1", "dosU=0", "dos150=2": bone number, 0 for the game's;
 * "avant150=2", "duke75=0", "duke150=1", "vfg75=0", "vfg150=1", "fra60=0", "fra100=1": line of FORWARD, "hind75=2" and "hind150=3": line of ON_HIND, 0 for the game's position */
static void VISE_CALL on_option(void *user, vise_str_view_t name, vise_str_view_t json)
{
    static const struct {
        const char *name;
        int kind;
    } WORDS[] = {{"dos75", 1}, {"dos150", 2}, {"dosU", 3}, {"dukedos75", 5}, {"dukedos150", 6}, {"vfgdos75", 8}, {"vfgdos150", 9}, {"heados75", 11}, {"frados60", 14}, {"frados100", 15}};
    char text[24];
    const size_t n = plain(json, text, sizeof text);
    int v, i, k;
    (void)user, (void)name;
    if (n < 5 || text[n - 2] != '=' || text[n - 1] < '0' || text[n - 1] > '9')
        return;
    v = text[n - 1] - '0';
    text[n - 2] = 0;
    if (!strcmp(text, "gestes") && v < 2)
        g_opt_motion = v;
    if (!strcmp(text, "avant150") && v <= FRONT_MAX)
        g_front = v;
    if (!strcmp(text, "hind75") && v <= FRONT_MAX)
        g_short[1] = v;
    if (!strcmp(text, "hind150") && v <= FRONT_MAX)
        g_short[2] = v;
    if (!strcmp(text, "duke75") && v <= FRONT_MAX)
        g_hand[5] = v;
    if (!strcmp(text, "duke150") && v <= FRONT_MAX)
        g_hand[6] = v;
    if (!strcmp(text, "vfg75") && v <= FRONT_MAX)
        g_hand[8] = v;
    if (!strcmp(text, "vfg150") && v <= FRONT_MAX)
        g_hand[9] = v;
    if (!strcmp(text, "fra60") && v <= FRONT_MAX)
        g_hand[14] = v;
    if (!strcmp(text, "fra100") && v <= FRONT_MAX)
        g_hand[15] = v;
    for (k = 0; k < (int)(sizeof WORDS / sizeof WORDS[0]); k++) {
        const int kind = WORDS[k].kind;
        if (strcmp(text, WORDS[k].name) || v > CHOICES[kind])
            continue;
        g_choice[kind] = v;
        for (i = 0; i < g_line_n; i++)
            if (g_lines[i].kind == kind && ptr(g_lines[i].at) == g_base + NAME_VT && word(g_lines[i].at + 8) == ATTR_BACK)
                poke(g_lines[i].at + 0x20, &BONES[v], 4);
    }
}

/* First weapon of the table with the same assembly: that one completes the drawer, shared by both */
static int owner(int g)
{
    int k = 0;
    while (WEAPONS[k].assembly != WEAPONS[g].assembly)
        k++;
    return k;
}

/* 1: in place, 0: not possible yet, -1: data differs from what is expected, do not insist */
static int install(uint64_t pieces, uint64_t looks, uint64_t models)
{
    static uint8_t door[MAX_DOORS][0x20];
    static uint32_t list[1024];
    uint64_t piece[MAX_MAGS], look[MAX_MAGS], model[MAX_MAGS], rows[MAX_MAGS], slots[GUNS], wdatas[GUNS];
    int g, i, ok[MAX_MAGS], k, done = 0;
    for (g = 0; g < GUNS; g++) { /* every weapon must be there before starting */
        const uint64_t weapon = find(ptr(g_base + WEAPONS_RVA), WEAPONS[g].weapon, 0, NULL);
        slots[g] = find_slot(WEAPONS[g].assembly);
        if (!weapon && slots[g] && owner(g) != g) { /* without it, the others still work */
            wdatas[g] = 0;
            continue;
        }
        if (g && (!weapon || !slots[g]) && g_late >= 10) { /* waited long enough: the other weapons lose nothing */
            wdatas[g] = 0;
            say("ak-tambours: une arme manque, ses chargeurs ne sont pas ajoutes");
            continue;
        }
        if (!weapon || !slots[g]) {
            if (g)
                g_late++;
            if (++g_tries == 40)
                say(slots[g] ? "ak-tambours: arme introuvable pour l'instant"
                             : "ak-tambours: tiroir magazine introuvable pour l'instant");
            return 0;
        }
        wdatas[g] = ptr(weapon + 0x10);
    }
    g_late = 0;
    g_line_n = g_hooks = 0;
    if (name_class(pieces, wdatas[0]))
        for (k = 1; k < KINDS; k++)
            g_hooks |= has_bones(k) << k;
    for (i = 0; i < N; i++) { /* nothing is visible to the game yet: a refusal here leaves no trace */
        const mag_t *d = &MAGS[i];
        ok[i] = !find(pieces, d->piece, 0, NULL) && !find(looks, d->look, 0, NULL) && !find(models, d->model, 1, NULL) &&
                (piece[i] = make_piece(d, pieces)) != 0 && (look[i] = make_look(d, looks)) != 0 &&
                (model[i] = make_model(d, models)) != 0;
    }
    for (g = 0; g < GUNS; g++) { /* is the weapon's drawer as expected? */
        const uint64_t slot = slots[g], wdata = wdatas[g];
        const uint32_t n = wdata ? word(wdata + 0x54) : 0, count = slot ? word(slot + 0xC) : 0;
        uint32_t c, z, good, mixed = 0;
        uint64_t kindof = 0;
        good = word(wdata + 8) == WEAPONS[g].weapon && n && n <= 1024 - MAX_MAGS && count == WEAPONS[g].doors &&
               count + MAX_MAGS <= MAX_DOORS && peek(ptr(wdata + 0x58), list, n * 4u) &&
               peek(ptr(slot + 0x10), door, count * 0x20u);
        for (c = 0; good && c < count; c++) { /* a gate: a look, and a "such part attached" condition */
            const uint64_t q = get64(door[c], 8);
            uint32_t known = 0;
            if (!c)
                kindof = ptr(q); /* the first one is the template for ours: it has to be simple */
            else if (q && (ptr(q) != kindof || word(q + 8) != 1)) { /* another type of condition: not read, kept as it is */
                mixed++;
                good = find(looks, get32(door[c], 0), 0, NULL) && !get64(door[c], 0x10) && !get64(door[c], 0x18);
                continue;
            }
            for (z = 0; z < n; z++)
                known |= list[z] == word(q + 0x10);
            good = known && word(q + 8) == 1 && !get64(door[c], 0x10) && !get64(door[c], 0x18);
        }
        good = good && mixed == WEAPONS[g].mixed;
        if (!good && owner(g) != g) { /* the other weapons lose nothing */
            wdatas[g] = 0;
            say("ak-tambours: une arme n'a pas les pieces attendues, elle est laissee comme elle est");
        }
        if (!good && owner(g) == g) {
            char text[] = "ak-tambours: arme 0 : tiroir different de celui attendu, portes 0, melees 0";
            text[18] = (char)('0' + g), text[64] = (char)('0' + count % 10), text[74] = (char)('0' + mixed % 10);
            for (i = 0; i < N; i++)
                if (MAGS[i].gun == g)
                    ok[i] = 0;
            if (wdata)
                say(text);
        }
    }
    for (i = k = 0; i < N; i++)
        if (ok[i])
            rows[k++] = model[i];
    if (!k || !publish(models, rows, k, 1))
        return -1;
    for (i = k = 0; i < N; i++)
        if (ok[i])
            rows[k++] = look[i];
    if (!publish(looks, rows, k, 0))
        return -1;
    for (i = 0; i < N; i++)
        if (ok[i] && !link_look(look[i], MAGS[i].model))
            ok[i] = 0;
    for (i = k = 0; i < N; i++)
        if (ok[i])
            rows[k++] = piece[i];
        else
            say("ak-tambours: un chargeur est refuse par le jeu et n'est pas ajoute");
    if (!k || !publish(pieces, rows, k, 0))
        return -1;
    for (g = 0; g < GUNS; g++) {
        const uint64_t slot = slots[g], wdata = wdatas[g];
        uint32_t n = wdata ? word(wdata + 0x54) : 0, count = slot ? word(slot + 0xC) : 0;
        const uint32_t before = count;
        uint64_t fresh_doors, fresh_list;
        uint8_t cond[0x18];
        if (owner(g) != g) { /* the drawer is already complete: these magazines are missing from the weapon's list */
            const uint32_t had = n;
            if (!wdata || !done || !peek(ptr(wdata + 0x58), list, n * 4u))
                continue;
            for (i = 0; i < N; i++)
                if (ok[i] && MAGS[i].gun == owner(g))
                    list[n++] = MAGS[i].piece;
            if (n == had)
                continue;
            fresh_list = store(list, n * 4u);
            if (!fresh_list || !poke(wdata + 0x58, &fresh_list, 8) || !poke(wdata + 0x50, &n, 4) || !poke(wdata + 0x54, &n, 4))
                return -1;
            say("ak-tambours: chargeurs aussi pour le Kozlov Hind");
            continue;
        }
        if (!n || !count || !peek(ptr(wdata + 0x58), list, n * 4u) || !peek(ptr(slot + 0x10), door, count * 0x20u) ||
            !peek(get64(door[0], 8), cond, sizeof cond))
            continue;
        for (i = 0; i < N; i++) {
            uint64_t c;
            if (!ok[i] || MAGS[i].gun != g)
                continue;
            put32(cond, 0x10, MAGS[i].piece);
            if (!(c = store(cond, sizeof cond)))
                continue;
            memset(door[count], 0, 0x20);
            put32(door[count], 0, MAGS[i].look);
            put64(door[count++], 8, c);
            list[n++] = MAGS[i].piece;
        }
        if (count == before)
            continue;
        fresh_doors = store(door, count * 0x20u);
        fresh_list = store(list, n * 4u);
        if (!fresh_doors || !fresh_list || !poke(wdata + 0x58, &fresh_list, 8) || !poke(wdata + 0x50, &n, 4) ||
            !poke(wdata + 0x54, &n, 4) || !poke(slot + 0x10, &fresh_doors, 8) || !poke(slot + 8, &count, 4) ||
            !poke(slot + 0xC, &count, 4))
            return -1;
        done += (int)(count - before);
    }
    g_added = done;
    return done ? 1 : -1;
}

/* Are the two functions that look for an animation really there? If not, the animations stay the game's. */
static int clips_ok(void)
{
    uint8_t a[sizeof FINDSET_CODE], b[sizeof GETCLIP_CODE];
    return peek(g_base + FINDSET_RVA, a, sizeof a) && !memcmp(a, FINDSET_CODE, sizeof a) &&
           peek(g_base + GETCLIP_RVA, b, sizeof b) && !memcmp(b, GETCLIP_CODE, sizeof b);
}

/* Are the functions used for the front hand really there? If not, the hand stays where the game puts it. */
static int boxes_ok(void)
{
    uint8_t a[16];
    size_t i;
    for (i = 0; i < sizeof BOX_CODE / sizeof BOX_CODE[0]; i++)
        if (!peek(g_base + BOX_CODE[i].rva, a, sizeof a) || memcmp(a, BOX_CODE[i].code, sizeof a))
            return 0;
    return 1;
}

static int code_ok(void)
{
    uint8_t a[sizeof ALLOC_CODE], b[sizeof LINK_CODE], c[sizeof KNOWN_CODE];
    return peek(g_base + ALLOC_RVA, a, sizeof a) && !memcmp(a, ALLOC_CODE, sizeof a) &&
           peek(g_base + LINK_RVA, b, sizeof b) && !memcmp(b, LINK_CODE, sizeof b) &&
           peek(g_base + KNOWN_RVA, c, sizeof c) && !memcmp(c, KNOWN_CODE, sizeof c);
}

/* Inventory objects: an added magazine without a record gets the address of its own. "budget" reads at most. */
static void repair(uint64_t pieces, int budget)
{
    uint8_t group[0x190], item[0x50];
    const uint64_t mgr = ptr(g_base + INVENTORIES_RVA);
    const uint32_t groups = word(mgr + 0x77C8);
    const uint64_t at = ptr(mgr + 0x77D0);
    int k;
    if (!mgr || !at || !groups || groups > 65536u)
        return;
    while (budget > 0) {
        if (!g_core) { /* next inventory */
            uint8_t inv[0x110];
            if (g_is > 15)
                g_is = 0, g_ig++;
            if (g_ig >= groups) {
                g_ig = 0;
                return; /* round finished: the next one on the next frame */
            }
            budget--;
            if (!peek(at + g_ig * 0x110ull, inv, sizeof inv)) {
                g_ig++, g_is = 0;
                continue;
            }
            while (g_is < 16 && inv[g_is] >= 0x80)
                g_is++;
            if (g_is < 16) {
                g_core = ptr(ptr(get64(inv, 0x18 + g_is * 16u) + 0x198) + 0x10);
                g_is++;
                g_gg = 0;
            }
            continue;
        }
        {
            const uint32_t n = word(g_core + 0x60);
            const uint64_t list = ptr(g_core + 0x68);
            if (!list || n > 65536u || g_gg >= n || !peek(list + g_gg * 0x190ull, group, sizeof group)) {
                g_core = 0;
                continue;
            }
            g_gg++;
            budget--;
            for (g_gs = 0; g_gs < 16; g_gs++) {
                const uint64_t o = group[g_gs] < 0x80 ? get64(group, 0x20 + g_gs * 0x18u) : 0;
                uint64_t row;
                uint32_t hash;
                if (!o)
                    continue;
                budget--;
                if (!peek(o, item, sizeof item) || get64(item, 0) != g_base + PART_VT || get64(item, 0x48) != 0)
                    continue;
                hash = word(get64(item, 0x38) + 8);
                for (k = 0; k < N; k++)
                    if (hash == MAGS[k].piece && (row = find(pieces, hash, 0, NULL)) != 0 && poke(o + 0x48, &row, 8))
                        g_repaired++;
            }
        }
    }
}

static void VISE_CALL on_tick(void *user, double dt)
{
    const vise_str_view_t ev = {"ak_tambours", 11}, fixed = {"ak_tambours_repare", 18}, yes = {"1", 1};
    uint64_t pieces, looks, models, list;
    int r;
    (void)user, (void)dt;
    if (g_ready && ++g_frames >= 120) { /* tells the shop script */
        g_frames = 0;
        g_host->emit_event(g_host->ctx, ev, yes, 0);
    }
    if (g_off)
        return;
    if (!g_base) {
        if (!(g_base = game_base()))
            return;
        if (!code_ok()) {
            g_off = 1;
            say("ak-tambours: version du jeu differente, rien n'est change");
            return;
        }
        g_clips_ok = clips_ok();
        g_boxes_ok = boxes_ok();
        if (!g_boxes_ok)
            say("ak-tambours: main avant laissee au jeu");
    }
    extras();
    front_hand();
    pieces = ptr(g_base + PIECES_RVA);
    list = ptr(pieces + 0x18);
    g_blob = ptr(g_base + BLOB_RVA);
    /* already in place in the current lists? (3 reads per frame, the game rebuilds them when loading a save) */
    if (g_ready && pieces == g_done_cat && list == g_said_at) {
        if (g_age < 5400) { /* about three minutes after each load, fast at first and then slowly */
            repair(pieces, g_age++ < 300 ? 3000 : 120);
            if (g_repaired) {
                g_repaired = 0;
                say("ak-tambours: chargeur de la sauvegarde remis en place");
                g_host->emit_event(g_host->ctx, fixed, yes, 0);
            }
        }
        return;
    }
    if (pieces == g_bad_cat && list == g_bad_list)
        return; /* refused with these records: wait for the game to rebuild them */
    if (!g_blob || !ready(pieces)) {
        g_ready = 0;
        return;
    }
    for (r = 0; r < N && !find(pieces, MAGS[r].piece, 0, &g_done_index); r++)
        ;
    if (r < N) { /* another mod rebuilt the list and kept ours */
        g_done_cat = pieces, g_said_at = list, g_ready = 1;
        return;
    }
    g_ready = 0;
    looks = ptr(g_base + LOOKS_RVA);
    models = ptr(g_base + MODELS_RVA);
    if (!ready(looks) || !ready(models) || !ready(ptr(g_base + WEAPONS_RVA)) || list != g_seen_cat) {
        g_seen_cat = list; /* wait for two identical frames */
        g_stable = 0;
        return;
    }
    if (g_stable-- > 0)
        return;
    r = install(pieces, looks, models);
    if (r > 0) {
        g_done_cat = pieces, g_said_at = ptr(pieces + 0x18), g_ready = 1;
        g_frames = 0;
        g_age = 0, g_ig = g_is = 0, g_core = 0;
        {
            char text[] = "ak-tambours: 00 chargeurs ajoutes";
            text[13] = (char)('0' + g_added / 10), text[14] = (char)('0' + g_added % 10);
            say(text);
        }
        {
            char text[] = "ak-tambours: os d'accroche : tambours 0, doubles tambours 0, en U 0, Duke 0 et 0, VF-G1 0 et 0, Heathen 0 et 0, FRA 0 et 0";
            text[38] = (char)('0' + (g_hooks >> 1 & 1)), text[58] = (char)('0' + (g_hooks >> 2 & 1));
            text[66] = (char)('0' + (g_hooks >> 3 & 1)), text[74] = (char)('0' + (g_hooks >> 5 & 1)), text[79] = (char)('0' + (g_hooks >> 6 & 1));
            text[88] = (char)('0' + (g_hooks >> 8 & 1)), text[93] = (char)('0' + (g_hooks >> 9 & 1));
            text[104] = (char)('0' + (g_hooks >> 11 & 1)), text[109] = (char)('0' + (g_hooks >> 12 & 1));
            text[116] = (char)('0' + (g_hooks >> 14 & 1)), text[121] = (char)('0' + (g_hooks >> 15 & 1));
            say(text);
        }
    } else if (r < 0) {
        g_bad_cat = pieces, g_bad_list = list;
        say("ak-tambours: rien d'ajoute pour cette partie");
    } else {
        g_stable = 30;
    }
}

VISE_PLUGIN_ENTRY(const vise_host_api_v1 *host, vise_plugin_info_v1 *info)
{
    const vise_str_view_t on_hand = {"ak_tambours_main", 16}, on_test = {"ak_tambours_option", 18};
    if (!vise_host_compatible(host))
        return VISE_ERR_ABI_MISMATCH;
    if (!info || !host->log || !host->register_tick || !host->unregister_tick || !host->invoke_native ||
        !host->emit_event || !host->subscribe_event || !host->unsubscribe_event)
        return VISE_ERR_INVALID_ARG;
    if (g_host)
        return VISE_ERR_ALREADY_REGISTERED;
    if (host->register_tick(host->ctx, on_tick, NULL, &g_tick) != VISE_OK)
        return VISE_ERR_INTERNAL;
    /* without these two messages, everything else still works */
    g_has_main = host->subscribe_event(host->ctx, on_hand, on_main, NULL, &g_said_main) == VISE_OK;
    g_has_option = host->subscribe_event(host->ctx, on_test, on_option, NULL, &g_said_option) == VISE_OK;
    g_host = host;
    memset(info, 0, sizeof *info);
    info->size = (uint32_t)sizeof *info;
    info->abi_major = VISE_ABI_MAJOR;
    info->abi_minor = VISE_ABI_MINOR;
    info->name.data = "ak-tambours", info->name.len = 11;
    info->version.data = "19", info->version.len = 2;
    info->author.data = "S1N4Y", info->author.len = 5;
#ifndef TAMB_TEST
    {
        const HMODULE nt = GetModuleHandleW(L"ntdll.dll");
        const FARPROC f = nt ? GetProcAddress(nt, "NtWriteVirtualMemory") : NULL;
        memcpy(&g_write, &f, sizeof g_write);
    }
#endif
    say("ak-tambours 21: pret");
    return VISE_OK;
}

VISE_PLUGIN_SHUTDOWN(const vise_host_api_v1 *host)
{
    if (!g_host || host != g_host)
        return;
    host->unregister_tick(host->ctx, g_tick);
    if (g_has_main)
        host->unsubscribe_event(host->ctx, g_said_main);
    if (g_has_option)
        host->unsubscribe_event(host->ctx, g_said_option);
    g_has_main = g_has_option = 0;
    g_host = NULL;
}
