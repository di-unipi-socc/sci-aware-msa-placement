:- use_module(library(solution_sequences)).

placement(Mode, Scope, App, P, SCI, Nodes) :-
    heuristicPlacement(Mode, Scope, App, P),
    placementSCI(Scope, App, P, SCI),
    involvedNodes(P, Nodes).

heuristicPlacement(Mode, _, App, P) :-
    heuristicParameters(Mode, K, Order, Greenness, Capacity, Centrality),
    servicesByOrder(Order, App, Services),
    nodesByCombinedScore(Greenness, Capacity, Centrality, Nodes),
    bestOfFirstKPlacements(K, App, Services, Nodes, P).

heuristicParameters(ordered(Order,Mode), K, Order, Greenness, Capacity, Centrality) :-
    heuristicWeights(Mode, K, Greenness, Capacity, Centrality).
heuristicParameters(Mode, K, resources, Greenness, Capacity, Centrality) :-
    heuristicWeights(Mode, K, Greenness, Capacity, Centrality).

heuristicWeights(greenonly(K), K, 1, 0, 0).
heuristicWeights(capacityonly(K), K, 0, 1, 0).
heuristicWeights(networkonly(K), K, 0, 0, 1).
heuristicWeights(balanced(K), K, 0.3, 0.3, 0.3).
heuristicWeights(weighted(K,Greenness,Capacity,Centrality), K, Greenness, Capacity, Centrality).

servicesByOrder(resources, App, Services) :- servicesByRequirement(App, Services).
servicesByOrder(traffic, App, Services) :- servicesByTraffic(App, Services).

servicesByRequirement(App, Services) :-
    application(App, Microservices, _),
    findall(candidate(Score,M),
        (member(M,Microservices), serviceRequirementScore(App,M,Score)),
        Candidates),
    sort(1, @=<, Candidates, Sorted),
    findall(M, member(candidate(_,M), Sorted), Services).

servicesByTraffic(App, Services) :-
    application(App, Microservices, _),
    findall(candidate(Traffic,M),
        (member(M,Microservices), serviceTraffic(App,M,Traffic)),
        Candidates),
    sort(1, @>=, Candidates, Sorted),
    findall(M, member(candidate(_,M), Sorted), Services).

nodesByCombinedScore(Greenness, Capacity, Centrality, Nodes) :-
    findall(candidate(Score,N), nodeScore(Greenness,Capacity,Centrality,N,Score), Candidates),
    sort(1, @=<, Candidates, Sorted),
    findall(N, member(candidate(_,N), Sorted), Nodes).

bestOfFirstKPlacements(K, App, Services, Nodes, BestP) :-
    findnsols(K, P, eligiblePlacement(Services, Nodes, P), Placements),
    bestTotalSCIPlacement(App, Placements, BestP).

bestTotalSCIPlacement(App, [P|Placements], BestP) :-
    placementSCI(components_and_network, App, P, SCI),
    bestTotalSCIPlacement(App, Placements, p(SCI,P), p(_,BestP)).

bestTotalSCIPlacement(App, [P|Placements], p(BestSCI,_), Best) :-
    placementSCI(components_and_network, App, P, SCI),
    SCI < BestSCI,
    bestTotalSCIPlacement(App, Placements, p(SCI,P), Best).
bestTotalSCIPlacement(App, [P|Placements], p(BestSCI,BestP), Best) :-
    placementSCI(components_and_network, App, P, SCI),
    SCI >= BestSCI,
    bestTotalSCIPlacement(App, Placements, p(BestSCI,BestP), Best).
bestTotalSCIPlacement(_, [], Best, Best).

componentPlacementSCI(App, P, SCI) :-
    componentPlacementSCI(App, P, Operational, Embodied),
    SCI is Operational + Embodied.
componentPlacementSCI(App, P, Operational, Embodied) :-
    application(App, _, Endpoints),
    functionalUnits(App, FunctionalUnits),
    sci(Endpoints, FunctionalUnits, P, Operational, Embodied).

placementSCI(components_only, App, P, SCI) :-
    componentPlacementSCI(App, P, SCI).
placementSCI(components_and_network, App, P, SCI) :-
    componentPlacementSCI(App, P, ComponentSCI),
    networkSCI(App, P, NetworkSCI),
    SCI is ComponentSCI + NetworkSCI.
