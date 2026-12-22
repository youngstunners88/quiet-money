"""d22 picture direction, second pass: one visual idea per video, a new scale on every beat. Writes production/d22/flow-plan.json (Flow lanes only)."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[2]
P = {
1: ("cinematic night film still, cold blue hour against burning sodium gold, wet reflections, 35mm grain, dramatic scale", [
 "looking straight down on a midnight city where glowing streets form the gears of one colossal golden clock, thousands of tiny partygoers streaming along the gear teeth, confetti falling",
 "extreme low angle inside a bar, a waterfall of champagne pouring down a towering pyramid of glasses taller than a building, one tiny bartender silhouette on a ladder",
 "a long line of people in party clothes riding a factory conveyor belt through rain into a huge glowing velvet doorway, seen from behind, industrial machinery overhead",
 "grey dawn apartment flooded ankle deep in confetti and deflated balloons, one person sitting on the floor against the wall with head in hands, a single shaft of cold light",
 "extreme macro of a sparkler burning down between dark fingers, the sparks shaped like a tiny exploding city skyline, pure black background",
 "aerial view of a vast snowfield at blue hour, a huge trampled crowd trail curving left, one single set of footprints breaking away to the right toward a small warm light",
 "a lone runner crossing an enormous suspension bridge at first light, fog below hiding a sleeping city, tiny figure, huge cables converging",
 "a blank open notebook on a frosted windowsill, frost crystals on the glass forming a mountain range lit by sunrise, extreme close",
 "close low angle of worn running boots being laced on a doorstep, the open door revealing a glowing sunrise street, breath in the cold air",
 "a dark kitchen before dawn, steam from a kettle rising in a column of light beside a glass jar filled with glowing coins",
 "a person in a long coat walking away down a silent snowy street, behind them a mansion party blazing gold through every window, long blue shadow",
 "sunrise over endless rooftops buried in snow, one figure standing on the highest roof facing the sun, the whole city still dark below"]),
3: ("rich documentary photography, deep greens, dew, warm practical light, shallow focus, tactile detail", [
 "a tall soil sack garden overflowing with leafy kale from every side, standing in a narrow alley of corrugated iron homes, golden morning light, low angle making it look like a tower",
 "a bird's eye view of a dense city where half the rooftops have become bright green terraced fields, tiny people working on them, morning haze",
 "one tiny balcony exploding with green herbs on the face of an enormous grey concrete apartment block, hundreds of empty balconies around it",
 "extreme macro of a seedling pushing out through a slit in a rough woven sack, soil grains and a dew drop catching the sun",
 "a smiling Kenyan woman in a bright headscarf lifting a full enamel bowl of fresh kale leaves toward the camera, warm evening light, alley behind",
 "eye level inside a tray of red cabbage microgreens so close it becomes a towering purple forest, sunbeams between the stems, mist on the ground",
 "a single microgreen sprout with two leaves glowing from within like a lantern against pure black, water beads on the stem, hard rim light",
 "four trays of differently coloured microgreens, purple, lime, crimson and deep green, on a sunlit wooden shelf, strong graphic stripes of colour",
 "a cavernous abandoned vertical farm, endless empty dark racks vanishing into the distance, one lonely magenta grow light still on, a single person standing under it",
 "an apartment tower at night with every window glowing green from small gardens inside, the whole building looking like a living tree against the dark city",
 "close up of kitchen scissors cutting a dense bunch of microgreens, tiny leaves flying in the air in sharp backlight, a plate of eggs below",
 "a young child with nose close to a windowsill garden at sunrise, face lit gold through green leaves, wonder in the eyes"]),
5: ("vivid surreal street photography, saturated market colour, hard sun and neon, honest human detail", [
 "a giant smartphone standing like a building in the middle of a crossroads, its left half a dark neon casino entrance, its right half a sunny open market stall with a shopkeeper",
 "a person lying in a dark bedroom held inside the glow of a phone, blue light pulling toward the screen like a tide, extreme close on the wide eye with the glow reflected",
 "sunrise bursting over a huge busy African open air market, hundreds of colourful umbrellas opening at once, high angle",
 "a small green painted kiosk in Nairobi with a friendly agent behind the counter, hands exchanging banknotes and a phone, golden afternoon light, busy street blurred behind",
 "a young phone repairer at a tiny roadside bench at night under one bare bulb, surrounded by hundreds of hanging phone parts like stars, focused face",
 "extreme macro of a cracked phone screen being lifted by a thin tool, the cracks catching rainbow light like a canyon seen from the air",
 "a juice seller in Accra laughing while filming a row of brilliantly coloured juice bottles with her phone, sun flaring through orange and pink bottles",
 "a clothes designer in a workshop filled with bold wax print fabric, holding up a finished dress to a phone on a tripod, window light, fabric flying",
 "a worn phone with a cracked corner resting on a thick stack of handwritten order slips, tape measure and coins around it, warm side light, close",
 "hands placing a freshly finished handmade leather sandal beside a phone lying face down on a workbench, morning light, wood shavings",
 "a huge hourglass standing in a street, the top half full of tiny glowing screens, the bottom half full of small handmade goods, long shadows",
 "a dusk street with one brilliantly lit stall among dark shutters, a seller silhouette holding a glowing phone up like a torch, wide"]),
6: ("epic aerial landscape cinematography, golden hour and storm skies, colossal scale, tiny human for scale", [
 "a desert solar farm so vast it curves over the horizon like a dark ocean, the sun reflected across thousands of panels as one burning river of gold, one tiny truck",
 "colossal white wind turbines rising through a sea of clouds at sunrise, one maintenance worker standing on top of a turbine, tiny, arms wide",
 "a continent at night seen from near space, city lights as golden veins, one sixth of the veins glowing bright green blue",
 "one small old wooden windmill alone on a bare hill under a gigantic black storm wall, a single beam of light on it",
 "a suburban valley at dusk, the sun dropping behind roofs with panels just as thousands of windows ignite at once, long violet shadows",
 "endless rows of white grid battery containers beside a solar field, a giant lightning bolt striking far behind them, wet ground reflecting",
 "extreme macro of a perfect water drop falling from a polished steel pipe, the whole sunrise landscape refracted inside the drop",
 "a huge steel bucket full of glowing blue light in a dark workshop, light leaking out through many holes in bright streams across the floor",
 "an immense refinery at night, hundreds of dark towers and steam, one single small tank glowing emerald green in the middle",
 "a dramatic coastline at sunrise with offshore turbines, a hillside town with rooftop panels and one enormous cargo ship leaving harbour, wide",
 "a person at a dark kitchen table studying an unfolded paper bill under one hanging lamp, the electricity meter glowing on the wall behind",
 "a small house with one golden window under an immense Milky Way sky, a single turbine turning on the far hill"]),
8: ("extreme cinematic still life, molten gold on deep black lacquer, single hard window light, museum quality detail", [
 "a shattered black ceramic bowl floating in darkness, all its pieces a finger apart, rivers of molten gold flowing between them to pull it back together",
 "an elderly Japanese craftsman bent over a black tea bowl, brushing gold powder along a crack with a fine brush, gold dust hanging in one beam of light",
 "a mountain of discarded kettles, toasters, phones and chairs as tall as a hill under a heavy grey sky, one person standing small at its foot holding a broken lamp",
 "extreme macro of a sealed black gadget like a fortress wall, one tiny unusual star shaped screw in the centre, hard raking light",
 "a washing machine opened like a clock on a workshop bench at night, its drum glowing with warm light, tools laid out like surgical instruments",
 "an antique wooden cabinet of a hundred tiny drawers, one drawer open and shining with small brass spare parts, warm light spilling out",
 "three objects standing on black stone in three separate pools of light, a folded paper, a small brass gear, a worn screwdriver",
 "a large old brass balance scale, a single golden gear on one side outweighing a big sealed cardboard box on the other, black background",
 "macro of a torn denim jacket elbow being stitched with glowing gold thread, the needle mid pull, fibres sharp",
 "a swollen damaged phone battery resting inside an open steel fire safe box on a concrete floor, cool blue light, warning mood, no flames",
 "a hand holding a cracked mug over an open bin, frozen just before letting go, one thin gold line starting to glow along the crack",
 "the gold seamed black bowl full of steaming green tea on a wooden table at dawn, two hands around it, sunlight igniting every gold seam"]),
10: ("moody psychological thriller film still, teal shadows and amber glow, anamorphic, slow dread, no gore", [
 "wide shot of a dark bedroom, a sleepless person sitting up in bed lit only by a phone, an empty shopping cart standing silently at the foot of the bed",
 "an empty jacket standing upright by itself with nobody inside it at the end of a long dark hallway, lit by cold phone glow, facing the camera",
 "three identical empty jackets floating in a row above a huge dark warehouse floor, long shadows of many hands reaching toward them from every side",
 "a giant old station clock melting down a bedroom wall, amber light behind it, a small person in pyjamas looking up at it",
 "extreme close up of a thumb hovering one millimetre above a glowing glass surface, amber light burning around the fingertip, everything else black",
 "a tired person at a bathroom mirror, the night side lit teal and the reflection standing in harsh grey morning light looking back disappointed",
 "a person calmly closing a heavy wooden wardrobe on a glowing floating jacket, a thin blade of light escaping through the last gap",
 "a phone glowing alone on a kitchen counter seen from a dark bedroom through a long hallway, the door half closed",
 "a leather wallet on a small table at the far end of an impossibly long dark hallway, one lamp above it, a tiny person starting the walk toward it",
 "a person sleeping peacefully in deep blue moonlight, through the window outside the empty jacket drifts away down an empty street",
 "a plain ordinary jacket hanging on the back of a kitchen chair in bright morning sun beside a breakfast plate, small and harmless",
 "close portrait of a person at dawn with a cup of coffee, a small relieved smile, the phone face down beside them, amber window light"]),
}
FACE = "vertical 9:16 composition, main subject in the upper two thirds, calm darker lower third, no text, no letters, no numbers, no logo, no watermark"
if __name__ == "__main__":
    plan = json.loads((R / "production/d22-plan.json").read_text())
    vids = []
    for v in plan["videos"]:
        if v["slot"] in P:
            look, ps = P[v["slot"]]
            assert len(ps) == 12
            for b, p in zip(v["beats"], ps):
                b["prompt"] = f"{p}. {look}. {FACE}"
            vids.append(v)
    vids.sort(key=lambda v: [1, 5, 3, 6, 10, 8].index(v["slot"]))
    (R / "production/d22/flow-plan.json").write_text(json.dumps({"day": plan["day"], "videos": vids}, indent=1))
    print(sum(len(v["beats"]) for v in vids), "stills")
