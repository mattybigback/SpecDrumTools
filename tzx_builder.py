"""The make-tzx command for building Spectrum kit tapes from raw audio."""
import make_image


def main():
    make_image.main(legacy=True)


if __name__ == "__main__":
    main()
