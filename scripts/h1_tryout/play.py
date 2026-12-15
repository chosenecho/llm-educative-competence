"""窗灯。仅用当前终端，不记录选择。"""
STEPS = range(4)
SEED = "##......"


def row(index, step):
    n = (index * step) % len(SEED)
    return SEED[-n:] + SEED[:-n]


def design(step):
    return [row(i, step) for i in range(6)]


def consistent(observed):
    return [s for s in STEPS if all(row(i, s) == v for i, v in observed.items())]


def challenge(step, visible=(0, 1, 2)):
    clues = {i: row(i, step) for i in visible}
    return clues, sorted({row(3, s) for s in consistent(clues)})


def show(step):
    print("每层右移", step, "格")
    print("\n".join(design(step)))


def main():
    step = 1
    puzzle = None
    print("窗灯  /  # 亮，. 暗。每层右移，越过右边的灯从左边回来。")
    show(step)
    print("只改右移量，看看灯光怎么走。输入 0、1、2 或 3。")
    print("g 猜第四行   a 看答案   f 只给成品并结束   回车或 q 结束")
    while True:
        try:
            token = input("> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return
        if token in ("", "q", "停", "停止", "算了", "退出"):
            return
        if token in ("f", "只给成品"):
            print("\n".join(design(step)))
            return
        if token == "g":
            # Switch to a different design, without changing the user's artwork.
            puzzle = (step + 2) % 4
            clues, _ = challenge(puzzle)
            print("换一栋楼。每层固定右移 0 到 3 格中的同一个数。第四行亮在哪里？")
            print("\n".join(clues.values()), "????????", sep="\n")
        elif token == "a":
            if puzzle is None:
                print("先用 g 显示猜灯题。")
                continue
            shift = puzzle
            _, answers = challenge(shift)
            print("猜灯题第四行", answers[0], "，每层右移", shift, "格。")
        elif token in ("0", "1", "2", "3"):
            step = int(token)
            show(step)
        else:
            print("0–3 换图，g 猜，a 揭晓，f 收图，回车退出。")


if __name__ == "__main__":
    main()
