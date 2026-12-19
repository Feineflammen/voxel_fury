"""Editable sign inscriptions, scoped to the current dimension."""
from blocks.block_definitions import SIGN_ID, base_content
from systems import facing

LINE_COUNT = 4
LINE_LENGTH = 24
inscriptions = {}
visuals = {}


def is_sign(bid):
    return base_content(bid) == SIGN_ID


def _remove_visual(pos):
    import world.world as w
    visual = visuals.pop(pos, None)
    if visual is not None:
        visual.enabled = False
        w.enqueue_destroy(visual)


def clear():
    for pos in tuple(visuals):
        _remove_visual(pos)
    inscriptions.clear()


def block_changed(pos, old_bid, new_bid):
    if is_sign(old_bid) and not is_sign(new_bid):
        inscriptions.pop(pos, None)
        _remove_visual(pos)


def lines_at(pos):
    return inscriptions.get(tuple(pos), ('',) * LINE_COUNT)


def _clean_lines(lines):
    cleaned = tuple(''.join(c for c in line if c.isprintable())[:LINE_LENGTH]
                    if isinstance(line, str) else '' for line in lines[:LINE_COUNT])
    return cleaned + ('',) * (LINE_COUNT-len(cleaned))


def set_lines(pos, lines):
    import world.world as w
    pos = tuple(pos)
    if not is_sign(w.world.get(pos)):
        return False
    cleaned = _clean_lines(lines)
    if any(cleaned):
        inscriptions[pos] = cleaned
    else:
        inscriptions.pop(pos, None)
    _remove_visual(pos)
    update()
    return True


def _inscription_texture(lines):
    """Bold, bright letters on an opaque dark panel for both wood variants."""
    from PIL import Image, ImageDraw, ImageFont
    from ursina import application, Texture
    image = Image.new('RGBA', (512, 288), (38, 25, 16, 255))
    draw = ImageDraw.Draw(image)
    draw.rectangle((4, 4, 507, 283), outline=(114, 81, 46, 255), width=4)
    font = ImageFont.truetype(str(application.internal_fonts_folder / 'VeraMono.ttf'), 32)
    for index, line in enumerate(lines):
        if line:
            draw.text((256, 52+61*index), line, font=font, anchor='mm',
                      fill=(255, 251, 228, 255), stroke_width=2, stroke_fill=(255, 251, 228, 255))
    return Texture(image, filtering='bilinear')


def update():
    import world.world as w
    import player.player_controller as pc
    if w.world_root is None or pc.player is None:
        return
    from ursina import Entity
    from ursina.shaders import unlit_shader
    for pos in tuple(visuals):
        if not is_sign(w.world.get(pos)) or (pc.player.position-visuals[pos].position).length() > 32:
            _remove_visual(pos)
    for pos, lines in inscriptions.items():
        if pos in visuals or not is_sign(w.world.get(pos)):
            continue
        if sum((a-b-.5)**2 for a, b in zip(pc.player.position, pos)) > 30**2:
            continue
        x, y, z = pos
        root = Entity(parent=w.world_root, position=(x+.5, y+.73, z+.5),
                      rotation_y=90*facing.get(pos))
        texture = _inscription_texture(lines)
        for side in (-1, 1):
            Entity(parent=root, model='quad', texture=texture, scale=(.852, .47),
                   z=side*.075, rotation_y=180 if side > 0 else 0, shader=unlit_shader)
        visuals[pos] = root


def snapshot():
    import world.world as w
    return [dict(pos=list(pos), lines=list(lines)) for pos, lines in inscriptions.items()
            if is_sign(w.world.get(pos, w.player_changes.get(pos)))]


def restore(data):
    import world.world as w
    clear()
    for entry in data if isinstance(data, list) else ():
        try:
            pos = tuple(int(n) for n in entry['pos'])
            lines = entry['lines']
            if len(pos) != 3 or not is_sign(w.player_changes.get(pos)) or not isinstance(lines, list):
                continue
            cleaned = _clean_lines(lines)
            if any(cleaned):
                inscriptions[pos] = cleaned
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
