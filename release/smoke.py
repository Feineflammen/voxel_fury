"""Verify an exported executable through its real engine startup."""
import json
import tempfile


def run(app, result_path):
    from panda3d.core import Filename
    from systems import music, sounds
    from systems import gameplay as gp
    from blocks.block_definitions import GAME_TITLE
    from world import native_chunks
    import geraeuschwerk
    import ui.menu as menu
    import world.world as world
    import world.save_load as save_load
    import player.player_controller as pc

    assert menu.menu_title_text == GAME_TITLE
    assert sounds._worker is not None, 'Audio preparation did not start'
    sounds._worker.join(90)
    assert sounds._ready, 'Audio preparation timed out'
    assert geraeuschwerk.ready_variants('block/stone/place'), 'External Geräuschwerk file or Node runtime unavailable'
    sounds.play('block/stone/place', 1.)
    assert sounds.history and sounds.history[-1].key == 'block/stone/place'
    tracks = []
    for track in music.TRACKS.values():
        path = (music.FOLDER / track).with_suffix('.ogg')
        sound = app.loader.loadSfx(Filename.from_os_specific(str(path)))
        assert path.is_file() and sound is not None and sound.length() > 0, f'Cannot read {path.name}'
        tracks.append(path.name)
    original_worlds_dir = save_load.WORLDS_DIR
    with tempfile.TemporaryDirectory(prefix='voxel-fury-smoke-') as directory:
        save_load.WORLDS_DIR = directory
        try:
            assert save_load.create_world('export_test', game_mode=gp.CREATIVE)
            menu.start_game('export_test')
            assert world.current_mode == 'game' and world.generated_chunks and pc.player.enabled
            app.graphicsEngine.renderFrame()
            generated_chunks = len(world.generated_chunks)
            menu.return_to_menu()
        finally:
            save_load.WORLDS_DIR = original_worlds_dir
    app.graphicsEngine.renderFrame()
    result_path.write_text(json.dumps({
        'game': GAME_TITLE, 'menu': menu.menu_title_text,
        'external_sound_file': str(geraeuschwerk._base / 'geraeuschwerk.js'),
        'audio_effects': len(geraeuschwerk.names()),
        'music_tracks': tracks, 'native_chunks': native_chunks.backend is not None,
        'generated_chunks': generated_chunks,
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    sounds.reset()
    app.destroy()
