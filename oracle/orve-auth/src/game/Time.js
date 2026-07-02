export class Time {
  constructor() {
    this.start = performance.now()
    this.current = this.start
    this.elapsed = 0
    this.delta = 0
  }

  update() {
    const now = performance.now()
    this.delta = Math.min((now - this.current) / 1000, 0.05)
    this.current = now
    this.elapsed = (this.current - this.start) / 1000
  }
}
