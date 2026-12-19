#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace terrain {

// Keep the arithmetic and seed wrap identical to world/terrain.py. Returning
// the biome index lets Python supply the block and biome definitions.
inline double hash2(int x, int z, std::uint32_t seed) {
    constexpr std::uint32_t mask = 0x7fffffffu;
    auto n = (std::uint32_t(x)*374761393u + std::uint32_t(z)*668265263u + seed*1274126177u) & mask;
    n = ((n ^ (n >> 13))*1103515245u) & mask;
    return double(n ^ (n >> 16))/mask;
}

inline double smooth(double t) { return t*t*(3-2*t); }
inline double unit(double value) { return std::max(0., std::min(1., value)); }

inline int round_even(double value) {
    const int lower = static_cast<int>(std::floor(value));
    const double fraction = value-lower;
    return lower + (fraction > .5 || (fraction == .5 && lower % 2 != 0));
}

inline double noise(double x, double z, std::uint32_t seed, double scale) {
    x *= scale;
    z *= scale;
    const int ix = static_cast<int>(std::floor(x)), iz = static_cast<int>(std::floor(z));
    const double fx = smooth(x-ix), fz = smooth(z-iz);
    const double a = hash2(ix, iz, seed), b = hash2(ix+1, iz, seed);
    const double c = hash2(ix, iz+1, seed), d = hash2(ix+1, iz+1, seed);
    return a+(b-a)*fx+(c-a)*fz+(a-b-c+d)*fx*fz;
}

inline int region(int x, int z, std::uint32_t seed) {
    if (hash2(static_cast<int>(std::floor(x/2.)), static_cast<int>(std::floor(z/2.)), seed+771) < .23)
        return 4;
    return std::min(8, static_cast<int>(hash2(x, z, seed+931)*9));
}

struct Profile {
    int biome, height;
};

inline Profile ocean_profile(double x, double z, std::uint32_t seed, bool legacy,
                             int biome_size, int height_raise, int water_level, int deep_floor,
                             const int* elevations) {
    const double sx = x/biome_size, sz = z/biome_size;
    const int gx = static_cast<int>(std::floor(sx)), gz = static_cast<int>(std::floor(sz));
    const double fx = sx-gx, fz = sz-gz, tx = smooth(fx), tz = smooth(fz);
    const int regions[] = {region(gx, gz, seed), region(gx+1, gz, seed),
                           region(gx, gz+1, seed), region(gx+1, gz+1, seed)};
    const double weights[] = {(1-tx)*(1-tz), tx*(1-tz), (1-tx)*tz, tx*tz};
    double elevation = 0., mountain = 0.;
    for (int i = 0; i < 4; ++i) {
        elevation += elevations[regions[i]]*weights[i];
        if (regions[i] == 3) mountain += weights[i];
    }
    int biome = regions[(fx >= .5 ? 1 : 0)+(fz >= .5 ? 2 : 0)];
    const double broad = noise(x, z, seed, .006)-.5;
    const double detail = noise(x, z, seed+99, .035)-.5;
    const double ridge = 1-std::abs(2*noise(x, z, seed+643, .013)-1);
    int height = round_even(elevation+broad*19+detail*(5+mountain*13)+mountain*ridge*27);
    const double distance = std::max(std::abs(x), std::abs(z));
    if (legacy && distance < 192) {
        const int old_height = 40+height_raise+round_even(
            (noise(x, z, seed, .035)+noise(x, z, seed+9999, .08)*.4)/1.4*8);
        const double blend = unit((distance-128)/64);
        height = round_even(old_height*(1-blend)+height*blend);
        if (distance < 128) biome = 0;
    }
    const double wx = x+(noise(x, z, seed+18031, .0011)-.5)*520;
    const double wz = z+(noise(x, z, seed+18032, .0011)-.5)*520;
    const double sea = noise(wx, wz, seed+18021, .0016)*.65+
                       noise(wx*.7, wz*1.4, seed+18033, .0038)*.25+
                       noise(x, z, seed+18034, .009)*.10;
    double strength = unit((.46-sea)/.13)*unit((distance-96)/128);
    if (legacy) strength *= unit((distance-192)/128);
    const double trench = noise(wx*.55, wz*1.6, seed+18022, .006)*.7+noise(wx, wz, seed+18035, .017)*.3;
    const int depth = 13+round_even(trench*22);
    const double abyss = smooth(unit((depth-23)/7.));
    const double floor = (water_level-depth)*(1-abyss)+deep_floor*abyss;
    height = round_even(height*(1-strength)+floor*strength);
    if (height < water_level-3) {
        constexpr int coral_reef = 9, kelp_forest = 10, deep_ocean = 11;
        biome = height < water_level-25 ? deep_ocean :
            (noise(x, z, seed+18023, .003) > .52 ? coral_reef : kelp_forest);
    }
    return {biome, height};
}

}  // namespace terrain
