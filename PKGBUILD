pkgname=hermes-desktop
pkgver=0.1.0
pkgrel=1
pkgdesc="A custom Wayland desktop session with the Hermes agent"
arch=("any")
url="https://github.com/atmahasan9-star/hermes-desktop"
license=("MIT")
depends=("gtk4" "python" "python-gobject" "sway")
makedepends=("git")
source=("git+${url}.git#branch=main")
sha256sums=("SKIP")

package() {
  cd "${srcdir}/${pkgname}"

  install -Dm644 LICENSE "${pkgdir}/usr/share/licenses/${pkgname}/LICENSE"
  install -Dm644 src/hermes_desktop/__init__.py \
    "${pkgdir}/usr/lib/${pkgname}/hermes_desktop/__init__.py"
  install -Dm644 src/hermes_desktop/__main__.py \
    "${pkgdir}/usr/lib/${pkgname}/hermes_desktop/__main__.py"
  install -Dm644 src/hermes_desktop/agent.py \
    "${pkgdir}/usr/lib/${pkgname}/hermes_desktop/agent.py"
  install -Dm644 src/hermes_desktop/app.py \
    "${pkgdir}/usr/lib/${pkgname}/hermes_desktop/app.py"
  install -Dm644 src/hermes_desktop/skills.py \
    "${pkgdir}/usr/lib/${pkgname}/hermes_desktop/skills.py"
  install -Dm755 desktop/hermes-desktop \
    "${pkgdir}/usr/bin/hermes-desktop"
  install -Dm755 desktop/hermes-desktop-session \
    "${pkgdir}/usr/bin/hermes-desktop-session"
  install -Dm644 desktop/sway.conf \
    "${pkgdir}/usr/share/${pkgname}/sway.conf"
  install -Dm644 desktop/hermes-desktop-session.desktop \
    "${pkgdir}/usr/share/wayland-sessions/hermes-desktop.desktop"
}
