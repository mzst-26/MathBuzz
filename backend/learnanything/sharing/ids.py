#package local ids, numbered in the order the course is read so the same course always gets the same ids


#maps the database ids of one course to the ids used inside a package
class IdMaps:

    def __init__(self):
        self.units = {}
        self.concepts = {}
        self.goals = {}
        self.questions = {}
        self.exercises = {}
        self.questionOrder = []
        self.exerciseOrder = []

    #the package id of a unit, made on first use
    def unit(self, oldId):
        if oldId not in self.units:
            self.units[oldId] = f"u{len(self.units) + 1}"
        return self.units[oldId]

    #the package id of a concept
    def concept(self, oldId):
        if oldId not in self.concepts:
            self.concepts[oldId] = f"c{len(self.concepts) + 1}"
        return self.concepts[oldId]

    #the package id of a goal
    def goal(self, oldId):
        if oldId not in self.goals:
            self.goals[oldId] = f"g{len(self.goals) + 1}"
        return self.goals[oldId]

    #the package id of a question, kept in the order of first use
    def question(self, oldId):
        if oldId not in self.questions:
            self.questions[oldId] = f"q{len(self.questions) + 1}"
            self.questionOrder.append(oldId)
        return self.questions[oldId]

    #the package id of an exercise, kept in the order of first use
    def exercise(self, oldId):
        if oldId not in self.exercises:
            self.exercises[oldId] = f"x{len(self.exercises) + 1}"
            self.exerciseOrder.append(oldId)
        return self.exercises[oldId]
