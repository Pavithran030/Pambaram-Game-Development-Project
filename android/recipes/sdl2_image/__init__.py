import configparser
import os

import sh
from pythonforandroid.logger import shprint
from pythonforandroid.recipe import BootstrapNDKRecipe


class LibSDL2Image(BootstrapNDKRecipe):
    """Build SDL2_image 2.8.2 with shallow submodule clones (fixes p4a #3135)."""

    version = '2.8.2'
    url = 'https://github.com/libsdl-org/SDL_image/releases/download/release-{version}/SDL2_image-{version}.tar.gz'
    dir_name = 'SDL2_image'

    patches = ['enable-webp.patch']

    def get_include_dirs(self, arch):
        return [
            os.path.join(self.ctx.bootstrap.build_dir, 'jni', 'SDL2_image', 'include')
        ]

    def prebuild_arch(self, arch):
        build_dir = self.get_build_dir(arch.arch)
        modules = configparser.ConfigParser()
        modules.read(os.path.join(build_dir, '.gitmodules'), encoding='utf-8')
        for section in modules.sections():
            rel_path = modules.get(section, 'path').strip()
            url = modules.get(section, 'url').strip()
            branch = modules.get(section, 'branch', fallback='').strip()
            clone_path = os.path.join(build_dir, rel_path)
            if not os.path.exists(clone_path) or not os.listdir(clone_path):
                cmd = ['clone', url, '--depth', '1']
                if branch:
                    cmd.extend(['-b', branch])
                cmd.extend([clone_path, '--recursive'])
                shprint(sh.git, *cmd)
        super().prebuild_arch(arch)


recipe = LibSDL2Image()
