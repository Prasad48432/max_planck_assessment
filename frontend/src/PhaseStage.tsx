import { Component, createRef } from 'react'
import type { ReactNode } from 'react'

type Props = { phaseKey: string; children: ReactNode }
type ExitPanel = { panel: HTMLElement; scrollTop: number }

export class PhaseStage extends Component<Props, object, ExitPanel | null> {
  private readonly current = createRef<HTMLDivElement>()
  private readonly outgoing = createRef<HTMLDivElement>()

  getSnapshotBeforeUpdate(previous: Props): ExitPanel | null {
    const current = this.current.current
    const section = current?.firstElementChild
    if (previous.phaseKey === this.props.phaseKey || !current || !(section instanceof HTMLElement)) {
      return null
    }

    // Capture the last painted panel before React replaces its live controls.
    const panel = section.cloneNode(true) as HTMLElement
    panel.removeAttribute('id')
    panel.querySelectorAll('[id]').forEach((element) => element.removeAttribute('id'))
    panel.style.opacity = String(Math.min(Number(getComputedStyle(current).opacity), .65))
    panel.classList.add('phase-departure')
    return { panel, scrollTop: section.querySelector('.chat-log')?.scrollTop ?? 0 }
  }

  componentDidUpdate(_previous: Props, _state: object, exit: ExitPanel | null) {
    const layer = this.outgoing.current
    if (!layer || !exit) return

    const { panel, scrollTop } = exit
    layer.replaceChildren(panel)
    const log = panel.querySelector('.chat-log')
    if (log) log.scrollTop = scrollTop

    const animation = panel.getAnimations?.()[0]
    const removePanel = () => panel.remove()
    if (animation) void animation.finished.then(removePanel, removePanel)
    else removePanel()
  }

  render() {
    const { phaseKey, children } = this.props
    return (
      <div className="phase-stage">
        <div ref={this.outgoing} className="phase-outgoing" aria-hidden="true" inert />
        <div ref={this.current} className="phase-current" key={phaseKey}>{children}</div>
      </div>
    )
  }
}
