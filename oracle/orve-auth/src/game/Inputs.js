export class Inputs {
  constructor() {
    this.keys = {}
    this.justPressed = {}
    this.prevKeys = {}

    this._onKeyDown = (e) => {
      if (['ArrowUp','ArrowDown','ArrowLeft','ArrowRight','KeyW','KeyA','KeyS','KeyD','KeyE','ShiftLeft','ShiftRight','ControlLeft','KeyB','KeyR'].includes(e.code)) {
        e.preventDefault()
      }
      if (!this.keys[e.code]) this.justPressed[e.code] = true
      this.keys[e.code] = true
    }

    this._onKeyUp = (e) => {
      this.keys[e.code] = false
    }

    window.addEventListener('keydown', this._onKeyDown)
    window.addEventListener('keyup', this._onKeyUp)
  }

  isDown(code) {
    return !!this.keys[code]
  }

  wasJustPressed(code) {
    return !!this.justPressed[code]
  }

  update() {
    this.justPressed = {}
  }

  destroy() {
    window.removeEventListener('keydown', this._onKeyDown)
    window.removeEventListener('keyup', this._onKeyUp)
  }
}
