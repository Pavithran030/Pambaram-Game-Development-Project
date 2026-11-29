from os.path import join

import sh
from pythonforandroid.logger import shprint
from pythonforandroid.recipe import Recipe
from pythonforandroid.util import current_directory


class JpegRecipe(Recipe):
    """Build libjpeg-turbo 2.0.1 with CMake >= 4.0 policy compatibility fix."""

    name = 'jpeg'
    version = '2.0.1'
    url = 'https://github.com/libjpeg-turbo/libjpeg-turbo/archive/{version}.tar.gz'
    built_libraries = {'libjpeg.a': '.', 'libturbojpeg.a': '.'}

    def build_arch(self, arch):
        build_dir = self.get_build_dir(arch.arch)

        with current_directory(build_dir):
            env = self.get_recipe_env(arch)
            toolchain_file = join(
                self.ctx.ndk_dir, 'build/cmake/android.toolchain.cmake'
            )

            shprint(sh.rm, '-rf', 'CMakeCache.txt', 'CMakeFiles/')
            shprint(
                sh.cmake,
                '-G', 'Unix Makefiles',
                '-DCMAKE_SYSTEM_NAME=Android',
                '-DCMAKE_POSITION_INDEPENDENT_CODE=1',
                '-DCMAKE_ANDROID_ARCH_ABI={arch}'.format(arch=arch.arch),
                '-DCMAKE_ANDROID_NDK=' + self.ctx.ndk_dir,
                '-DCMAKE_C_COMPILER={cc}'.format(cc=arch.get_clang_exe()),
                '-DCMAKE_CXX_COMPILER={cc_plus}'.format(
                    cc_plus=arch.get_clang_exe(plus_plus=True)
                ),
                '-DCMAKE_BUILD_TYPE=Release',
                '-DCMAKE_INSTALL_PREFIX=./install',
                '-DCMAKE_TOOLCHAIN_FILE=' + toolchain_file,
                '-DANDROID_ABI={arch}'.format(arch=arch.arch),
                '-DANDROID_ARM_NEON=ON',
                '-DENABLE_NEON=ON',
                # Static libs satisfy pygame linkage directly without extra shared libs.
                '-DENABLE_SHARED=0',
                '-DENABLE_STATIC=1',
                # Explicit CLI policy flag for CMake >= 4.0 (CMakeLists.txt specifies 2.8.12).
                '-DCMAKE_POLICY_VERSION_MINIMUM=3.5',
                _env=env,
            )
            shprint(sh.make, _env=env)


recipe = JpegRecipe()
