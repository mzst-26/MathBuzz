#makes a pdf in two steps, pandoc writes typst and typst compiles it, neither can read outside the work folder
import subprocess
import sys


#run one command and stop with its error text
def step(argv):
    done = subprocess.run(argv, capture_output=True, text=True, timeout=120)
    if done.returncode != 0:
        sys.stderr.write("Error: " + (done.stderr.strip().splitlines() or ["failed"])[-1] + "\n")
        sys.exit(1)


#pandoc argv comes from the run file, then typst compiles the typst file
def main(argv):
    typstPath = argv[1]
    root = argv[2]
    typFile = argv[3]
    pdfFile = argv[4]
    pandocArgv = argv[5:]
    step(pandocArgv)
    step([typstPath, "compile", "--root", root, typFile, pdfFile])


main(sys.argv)
