import Particles, { ParticlesProvider } from "@tsparticles/react";
import { loadSlim } from "@tsparticles/slim";

// Same particle settings as the Figma login design.
export default function LoginBackground() {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  return (
    <>
      <ParticlesProvider init={loadSlim}>
        <Particles
          id="login-particles"
          className="login-particles"
          options={{
            fullScreen: { enable: false },
            background: { color: { value: "transparent" } },
            fpsLimit: 60,
            detectRetina: true,
            particles: {
              color: { value: ["#3fc0bb", "#7bd4cf", "#2b7f83"] },
              links: { color: "#287a78", distance: 110, enable: true, opacity: 0.14, width: 1 },
              move: { enable: !reduceMotion, direction: "none", outModes: { default: "bounce" }, random: true, speed: 0.45, straight: false },
              number: { density: { enable: true, width: 900, height: 700 }, value: 300},
              opacity: { value: { min: 0.16, max: 0.5 } },
              shape: { type: "circle" },
              size: { value: { min: 1, max: 2.8 } },
            },
            interactivity: {
              detectsOn: "window",
              events: { onHover: { enable: !reduceMotion, mode: ["grab", "attract"] }, resize: { enable: true } },
                modes: {
               grab: { distance: 185, links: { opacity: 0.5 } },
              attract: { distance: 260, duration: 0.4, speed: 1.6 },
               },
            },
            pauseOnBlur: true,
            pauseOnOutsideViewport: true,
          }}
        />
      </ParticlesProvider>
      <div className="login-ambient" aria-hidden="true" />
    </>
  );
}