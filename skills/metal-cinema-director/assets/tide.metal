#include <metal_stdlib>
using namespace metal;
// Tide Gates. Coordinates are in world space; +Z is the flight direction.
float hash2(float2 p) {
  uint2 bits = as_type<uint2>(p);
  uint i = (bits.x * 2246822519u) ^ (bits.y * 3266489917u);
  i ^= i >> 15;
  i *= 2654435761u;
  i ^= i >> 13;
  i *= 1597334677u;
  return float((i ^ (i >> 16)) & 0xffffffu) / 16777216.0f;
}
float noise2(float2 p) {
  float2 i = floor(p), f = fract(p);
  f = f * f * (3. - 2. * f);
  return mix(mix(hash2(i), hash2(i + float2(1, 0)), f.x),
             mix(hash2(i + float2(0, 1)), hash2(i + 1.), f.x), f.y);
}
float detail(float2 p) {
  float val = 0, amp = .52;
  for (int i = 0; i < 5; i++) {
    val += amp * noise2(p);
    p = float2(p.x * 1.78 + p.y * 1.13, p.x * 1.13 - p.y * 1.78) + 4.53;
    amp *= .5;
  }
  return val;
}
float3 heavens(float3 d, float time) {
  float2 a = d.xy / max(.01f, d.z);
  float ay = max(0.f, a.y);
  float3 warm = float3(1., .48, .207);
  float3 sky = mix(float3(1.32, .634, .36), float3(.076, .143, .245),
                   smoothstep(-.02f, .34f, ay));
  sky = mix(sky, float3(.012, .032, .081), smoothstep(.26f, .73f, ay));
  float2 s = a - float2(-.048, .070);
  float r = length(s);
  float2 stars = a * 344.;
  float sh = hash2(floor(stars));
  sky += smoothstep(.983f, 1.f, sh) *
         (1. - smoothstep(.0f, .27f, length(fract(stars) - .5))) *
         smoothstep(.21f, .43f, ay) * 1.5;
  float2 q = a - float2(.064, .284);
  float l = length(q);
  float disk = 1. - smoothstep(.183f, .184f, l);
  float3 n = float3(q / .184, sqrt(saturate(1. - l * l / (.184 * .184))));
  float shade = dot(n, normalize(float3(-.84, -.71, -.34)));
  float stripe =
      detail(float2(q.x * 23., 82. * (q.y - .24 * q.x + .058 * n.z)));
  float3 planet =
      mix(float3(.048, .066, .103), float3(.206, .208, .23), stripe * .62);
  planet += warm * (.6 + stripe * .72) * pow(saturate(shade), 1.4);
  planet += warm * pow(1. - n.z, 4.) * (.09 + 1.37 * saturate(shade + .25));
  sky = mix(sky, mix(planet, sky, .10 + .56 * exp(-ay * 9.)), disk);
  sky += float3(1., .66, .37) * exp(-abs(l - .184) * 124.) *
         (.018 + .20 * saturate(shade));
  float2 rr = float2(.98 * q.x + .20 * q.y, (-.20 * q.x + .98 * q.y) * 6.8);
  float rad = length(rr);
  float band = smoothstep(.223f, .230f, rad) *
               (1. - smoothstep(.343f, .361f, rad)) *
               (1. - disk * step(0.f, rr.y));
  float trim = .18 + .32 * noise2(float2(rad * 157., 6.)) +
               .16 * noise2(float2(rad * 754., 9.));
  trim *= 1. - .88 * smoothstep(.286f, .288f, rad) *
                   (1. - smoothstep(.297f, .298f, rad));
  sky = mix(sky, float3(1, .71, .49) * (1.12f - rad), band * trim);
  float haze = detail(a * float2(4., 48.) + float2(time * .06, 2.));
  sky = mix(sky, float3(.52, .265, .183),
            .37 * smoothstep(.36f, .76f, haze) * exp(-ay * 6.f));
  sky += float3(1., .52, .17) * (.028 / (r + .021) + 1.2 * exp(-r * 21.));
  sky += float3(8., 6., 3.3) * (1. - smoothstep(.020f, .021f, r));
  for (int i = 0; i < 4; i++) {
    float x = a.x * (3.75 + i * .79) + i * 28.34;
    float peak = detail(float2(x, 12.3 + i * 15.67));
    float ht = (.095 - i * .018) * (.35 + peak * 1.3) *
                   smoothstep(.03f, .46f, abs(a.x + .03)) +
               .048 * peak - .008 - i * .005;
    float3 hill =
        mix(float3(.13, .103, .137), float3(.02, .041, .069), float(i) * .29) +
        warm * (.38 - .087 * i) * exp(-r * 2.8);
    sky = mix(sky, hill, 1. - smoothstep(ht - .0004f, ht + .0004f, a.y));
  }
  return sky;
}
// Intersect the gate planes only up to the water hit. Trace the reflection
// from the water surface to account for partially submerged rings.
float3 arcs(float3 o, float3 d, float3 col, float limit) {
  for (int i = 4; i >= 0; --i) {
    float z = float(i) * 6.4 + 1.;
    float t = (z - o.z) / d.z;
    if (t <= 0. || t > limit)
      continue;
    float R = 3.92 + .20 * i;
    float2 p = o.xy + t * d.xy - float2(.53 * sin(i * 1.73), -.09);
    float r = length(p);
    float ang = atan2(p.y, p.x);
    float w = max(.002f, .00057 * t);
    float surf = detail(p * float2(7., 5.));
    float outer = R + .53;
    float body = smoothstep(R - w, R + w, r) *
                 (1. - smoothstep(outer - w, outer + w, r));
    float gold = .50 + .38 * cos(ang * 2.1 + .4);
    float3 stone = (.32 + surf) * float3(.021, .033, .045) +
                   float3(.042, .024, .016) * gold;
    stone *= .67 + .39 * smoothstep(.012f, .038f,
                                    abs(fract(ang * 12.7324 + .5) - .5));
    stone += float3(.275, .166, .072) * exp(-16. * abs(outer - .07 - r)) *
             (.21 + gold);
    stone += float3(.152, .083, .054) * smoothstep(R + .22f, R + .24f, r) *
             (1. - smoothstep(R + .25f, R + .26f, r));
    float lin = abs(r - R - .047);
    float blocks = fract(ang * 6.3662 + .5);
    float shine = (1. - smoothstep(.008f, .008f + w, lin)) *
                  (.6 + .4 * step(.032f, blocks));
    stone += float3(4.4, 2.32, .88) * shine;
    stone += float3(1.26, .47, .14) * exp(-abs(r - R) * 85.);
    float3 fog = float3(.46, .265, .17) * (1. - exp(-t * .009));
    col = mix(col, stone + fog, body);
    col += float3(1., .38, .096) *
           (.135 * exp(-lin * 15.) + .019 * exp(-lin * 3.));
  }
  return col;
}
float3 vista(float3 o, float3 d, float time) {
  return arcs(o, d, heavens(d, time), 1e5f);
}
kernel void draw(device uchar4 *out [[buffer(0)]],
                 constant float4 &par [[buffer(1)]],
                 constant int &look [[buffer(2)]],
                 uint2 id [[thread_position_in_grid]]) {
  float2 uv = (float2(id) + .5 - par.xy * .5) / par.y;
  uv.y = -uv.y;
  float u = par.z;
  // Use the same trajectory as the score, evaluated by the host in seconds.
  float t = par.w;
  float3 eye = float3(-.91 + 1.36 * t + .20 * sin(t * 5.),
                      1.74 - 1.05 * smoothstep(0.f, .89f, t), -7.7 + 24.5 * t);
  float3 f = normalize(float3(.082 - .127 * t, .044 + .075 * t, .999));
  float3 right = normalize(cross(float3(0, 1, 0), f)), up = cross(f, right);
  float3 ray = normalize(f + (.96 - .07 * t) * (uv.x * right + uv.y * up));
  float3 color;
  if (ray.y >= -.00005)
    color = vista(eye, ray, u);
  else {
    float fly = -eye.y / ray.y;
    float3 pt = eye + ray * fly;
    float offset =
        .014 * (noise2(pt.xz * float2(.66, 1.43) + float2(.7, 1.9) * u) - .5) +
        .004 * sin(6. * pt.z - 9. * u + 2. * pt.x);
    fly *= 1. - offset / eye.y;
    pt = eye + ray * fly;
    float2 p = pt.xz;
    float fade = 1. / (1. + fly * .025);
    float2 drift = float2(u * 1.6, u * 2.9);
    float2 st = p * float2(1.41, 4.8);
    st.y += .34 * noise2(p * .78 + drift) + .19 * sin(.93 * p.x + u * 3.);
    // Suppress fine ripples at grazing angles to reduce shimmer.
    float fine = smoothstep(.1f, .85f, fade);
    float wave = noise2(st * .52 + drift) +
                 .42 * noise2(st * 1.47 - drift * 1.3) +
                 mix(.1475f,
                     .20 * noise2(st * 3.1 + drift * 2.2) +
                         .095 * noise2(st * 6.73 - drift * 4.2),
                     fine);
    float2 grad = float2(noise2(st * .76 - drift) - .5, wave - .84);
    float3 norm =
        normalize(float3(grad.x * .055 * fade, 1., grad.y * .090 * fade));
    float3 refl = reflect(ray, norm);
    refl.y = abs(refl.y);
    color = vista(pt, refl, u);
    color *= float3(.78, .87, .92) * (.34 + .58 * pow(1. + ray.y, 4.));
    color +=
        float3(.005, .045, .067) * (.65 + wave) * (1. - pow(1. + ray.y, 5.));
    color += float3(1., .55, .175) * exp(-abs(refl.x / refl.z + .048) * 35.) *
             exp(-abs(refl.y - .075) * 12.) * .52;
    color = arcs(eye, ray, color, fly);
  }
  color *= float3(.89, .89, .92) * (1. - .36 * dot(uv, uv));
  if (look == 1)
    color = mix(color, color.bgr, .43) * float3(.54, .88, 1.36);
  if (look == 2)
    color = color * float3(1.32, .71, .52) + float3(.009, .001, .014);
  color = max(color, float3(0));
  color = 1. - 1. / (1. + color * (1.32 + color * 3.75));
  color = pow(color, float3(.4545)) + (hash2(float2(id)) - .5) * .006;
  out[id.y * uint(par.x) + id.x] =
      uchar4(uchar3(saturate(color) * 255. + .5), 255);
}
