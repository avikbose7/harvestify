import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    ListFlowable,
    ListItem,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


OUTPUT = "output/pdf/mca_grand_viva_notes.pdf"


def p(text, style):
    return Paragraph(text, style)


styles = getSampleStyleSheet()
styles.add(
    ParagraphStyle(
        "CoverTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=25,
        leading=31,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#18324a"),
        spaceAfter=14,
    )
)
styles.add(
    ParagraphStyle(
        "CoverSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=12.5,
        leading=18,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#334155"),
    )
)
styles.add(
    ParagraphStyle(
        "Subject",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=21,
        textColor=colors.white,
        backColor=colors.HexColor("#18324a"),
        borderPadding=(7, 8, 7, 8),
        spaceBefore=10,
        spaceAfter=8,
    )
)
styles.add(
    ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        leading=15,
        textColor=colors.HexColor("#0f5132"),
        spaceBefore=8,
        spaceAfter=4,
    )
)
styles.add(
    ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.6,
        leading=11.3,
        alignment=TA_LEFT,
        spaceAfter=3,
    )
)
styles.add(
    ParagraphStyle(
        "Small",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=7.7,
        leading=9.8,
        spaceAfter=2,
    )
)
styles.add(
    ParagraphStyle(
        "Bold",
        parent=styles["Body"],
        fontName="Helvetica-Bold",
    )
)
styles.add(
    ParagraphStyle(
        "Q",
        parent=styles["Body"],
        leftIndent=8,
        firstLineIndent=-8,
        spaceAfter=2,
    )
)


def bullet_list(items, style="Body"):
    return ListFlowable(
        [ListItem(p(item, styles[style]), leftIndent=10) for item in items],
        bulletType="bullet",
        start="circle",
        leftIndent=14,
        bulletFontSize=5,
        spaceAfter=4,
    )


def numbered(items, style="Body"):
    return ListFlowable(
        [ListItem(p(item, styles[style]), leftIndent=13) for item in items],
        bulletType="1",
        leftIndent=15,
        spaceAfter=4,
    )


SUBJECTS = [
    {
        "title": "MCAN-101: Programming Concept with Python",
        "hot": [
            "Explain algorithm, flowchart, pseudocode, and why stepwise refinement helps.",
            "Know Python data types, mutability, control statements, functions, files, exceptions, classes, modules, NumPy, Pandas, and Matplotlib basics.",
            "Be ready to trace a small Python program and predict output.",
        ],
        "notes": [
            ("Computer Fundamentals", [
                "A computer system has input unit, CPU, memory, storage, and output unit. CPU includes ALU, control unit, and registers.",
                "Compiler translates complete source code before execution; interpreter translates and runs line by line. Python is commonly executed through an interpreter/bytecode VM.",
                "Number systems: decimal base 10, binary base 2, octal base 8, hexadecimal base 16. 1's complement flips bits; 2's complement is 1's complement plus 1.",
                "ASCII stores characters in 7/8 bits. IEEE-754 floating point stores sign, exponent, and mantissa, so decimal fractions may have rounding error.",
            ]),
            ("Python Basics", [
                "Variables are names bound to objects. Python is dynamically typed: type is checked at runtime.",
                "Common types: int, float, bool, str, list, tuple, dict, set. Lists/dicts/sets are mutable; strings/tuples are immutable.",
                "Operator precedence decides evaluation order. Use parentheses in viva examples to avoid ambiguity.",
                "Selection uses if/elif/else. Repetition uses for over sequences and while for condition-based looping. break exits a loop; continue skips to next iteration; pass is a placeholder.",
            ]),
            ("Collections and Functions", [
                "List is ordered and mutable; tuple is ordered and immutable; set is unordered with unique elements; dictionary stores key-value pairs.",
                "Function advantages: reuse, modularity, testing, and abstraction. Parameters receive input; return sends output back to caller.",
                "Default parameter values are evaluated once at function definition, so avoid mutable defaults like list/dict.",
                "Recursion solves a problem by calling the same function on smaller input. It must have a base case.",
            ]),
            ("Files, Exceptions, OOP, Modules", [
                "File modes: r read, w write/overwrite, a append, b binary. with open(...) automatically closes files.",
                "Exception handling: try contains risky code, except handles error, finally runs cleanup, raise throws an exception.",
                "Class is a blueprint; object is an instance. __init__ initializes object state. self refers to the current object.",
                "Inheritance reuses parent behavior; polymorphism lets the same method call behave differently for different objects.",
                "Module is a .py file; package is a folder of modules. import loads reusable code.",
            ]),
            ("Data Analysis Libraries", [
                "NumPy ndarray stores homogeneous numerical data efficiently and supports vectorized operations.",
                "Pandas Series is 1D labelled data; DataFrame is 2D labelled tabular data. Useful operations: read_csv, head, describe, groupby, merge, fillna.",
                "Matplotlib creates plots: line plot for trends, bar plot for categories, scatter plot for relationships, histogram/boxplot for distribution.",
            ]),
        ],
        "comparisons": [
            ("List vs Tuple", "List is mutable and uses []; tuple is immutable and uses (). Tuple is safer for fixed records."),
            ("break vs continue", "break terminates the nearest loop; continue skips remaining statements of the current iteration."),
            ("Module vs Package", "Module is one Python file; package is a collection of modules arranged in a directory."),
        ],
        "questions": [
            "What is the difference between compiler and interpreter?",
            "Why are strings immutable in Python?",
            "Explain try-except-finally with one example.",
            "What is the difference between list, tuple, set, and dictionary?",
            "What is the purpose of NumPy and Pandas?",
        ],
    },
    {
        "title": "MCAN-102: Relational Database Management System",
        "hot": [
            "Focus on keys, ER model, relational model, normalization, SQL, transactions, concurrency, recovery, and PL/SQL objects.",
            "Viva often asks definitions plus small examples: primary key, foreign key, 3NF, BCNF, join, transaction, trigger.",
        ],
        "notes": [
            ("DBMS Basics and Architecture", [
                "DBMS is software for defining, storing, retrieving, and controlling data. It reduces redundancy, improves sharing, security, integrity, and backup.",
                "Three-level architecture: external view for users, conceptual schema for logical structure, internal schema for physical storage. Data independence hides lower-level changes.",
                "DBA manages schema, users, security, performance, backup, and recovery.",
                "Data model describes data, relationships, constraints, and operations. Relational model represents data as tables.",
            ]),
            ("ER Model and Relational Concepts", [
                "Entity is a real-world object; attribute describes it; relationship connects entities. Cardinality can be 1:1, 1:N, or M:N.",
                "Super key uniquely identifies a row. Candidate key is minimal super key. Primary key is selected candidate key. Foreign key references another table.",
                "Relational algebra operations: selection, projection, union, set difference, Cartesian product, join, division.",
            ]),
            ("Integrity and Normalization", [
                "Entity integrity: primary key cannot be null. Referential integrity: foreign key must match referenced key or be null if allowed.",
                "Functional dependency X -> Y means X uniquely determines Y.",
                "1NF removes repeating groups; 2NF removes partial dependency on composite key; 3NF removes transitive dependency; BCNF requires every determinant to be a candidate key.",
                "4NF handles multivalued dependencies; 5NF handles join dependencies. Good decomposition should be lossless and preferably dependency preserving.",
            ]),
            ("File Organization and Indexing", [
                "Heap file stores records unordered. Sequential file stores records sorted by key. Indexed file uses an index for faster access. Hash file maps key to bucket.",
                "Index improves search speed but adds storage and update cost. B+ tree is common for range queries because data pointers are in leaf nodes.",
            ]),
            ("SQL and PL/SQL", [
                "DDL: CREATE, ALTER, DROP. DML: INSERT, UPDATE, DELETE. DQL: SELECT. DCL: GRANT, REVOKE. TCL: COMMIT, ROLLBACK, SAVEPOINT.",
                "Joins combine tables: inner, left, right, full, self, cross. GROUP BY groups rows; HAVING filters groups; WHERE filters rows.",
                "View is a virtual table based on a query. Sequence generates numbers. Synonym is an alias.",
                "PL/SQL block has declaration, executable, and exception sections. Cursor processes query result row by row. Trigger runs automatically on events.",
            ]),
            ("Transactions and Recovery", [
                "ACID: Atomicity, Consistency, Isolation, Durability.",
                "Concurrency issues: lost update, dirty read, unrepeatable read, phantom read. Serializability ensures correct concurrent schedules.",
                "Two-phase locking has growing phase for acquiring locks and shrinking phase for releasing locks. It helps serializability but may cause deadlock.",
                "Recovery uses log, checkpoint, redo, undo, backup, and restore.",
            ]),
        ],
        "comparisons": [
            ("Primary Key vs Foreign Key", "Primary key uniquely identifies rows in its own table; foreign key references a key in another table."),
            ("3NF vs BCNF", "BCNF is stricter. In BCNF every determinant must be a candidate key."),
            ("WHERE vs HAVING", "WHERE filters rows before grouping; HAVING filters groups after GROUP BY."),
        ],
        "questions": [
            "Explain the three-level DBMS architecture.",
            "What is normalization and why is it needed?",
            "What is a functional dependency?",
            "Explain ACID properties.",
            "What is a trigger? How is it different from a procedure?",
        ],
    },
    {
        "title": "MCAN-103: Computer Organization and Architecture",
        "hot": [
            "Prepare digital logic, instruction set architecture, CPU datapath, pipelining, memory hierarchy, I/O, and parallel processing.",
            "Be ready to explain how an instruction travels through fetch, decode, execute, memory, write-back.",
        ],
        "notes": [
            ("Digital Logic Design", [
                "Boolean algebra works with 0/1 values and operators AND, OR, NOT. De Morgan: (AB)' = A' + B', (A+B)' = A'B'.",
                "Combinational circuits output depends only on current input: adder, subtractor, decoder, encoder, multiplexer.",
                "Sequential circuits depend on input and past state: latch, flip-flop, register, counter. Flip-flops store one bit.",
                "K-map minimizes Boolean expressions by grouping adjacent 1s to reduce gates.",
            ]),
            ("Instruction Set Architecture", [
                "ISA is the programmer-visible interface: instructions, registers, addressing modes, data types, and memory model.",
                "Big-endian stores most significant byte at lower address; little-endian stores least significant byte first.",
                "Addressing modes: immediate, register, direct, indirect, indexed, base-relative.",
                "RISC uses simple fixed-length instructions and many registers. CISC uses richer complex instructions.",
            ]),
            ("Processing Unit and Pipelining", [
                "Instruction cycle: fetch instruction, decode, fetch operands, execute, access memory if needed, write result.",
                "Control unit generates control signals. Hardwired control is faster; microprogrammed control is easier to modify.",
                "Pipelining overlaps instruction stages to improve throughput. Hazards: structural, data, and control hazards.",
                "Solutions include forwarding, stalls, branch prediction, and delayed branching. Speedup is limited by hazards and imbalance.",
            ]),
            ("Memory and I/O", [
                "Memory hierarchy: registers, cache, main memory, secondary storage. Higher levels are faster, smaller, and costlier.",
                "Cache uses locality of reference: temporal locality and spatial locality. Mapping can be direct, associative, or set-associative.",
                "Virtual memory gives each process a large logical address space and uses paging to map virtual pages to physical frames.",
                "I/O techniques: programmed I/O, interrupt-driven I/O, DMA. DMA transfers blocks without continuous CPU involvement.",
            ]),
            ("Parallel Processing", [
                "SIMD executes one instruction on multiple data items. MIMD executes multiple instruction streams.",
                "Multiprocessors share memory; multicomputers use distributed memory. Cache coherence keeps shared cached copies consistent.",
            ]),
        ],
        "comparisons": [
            ("RISC vs CISC", "RISC has simpler fixed instructions and load/store design; CISC has complex variable instructions."),
            ("Hardwired vs Microprogrammed", "Hardwired control is faster; microprogrammed control is more flexible."),
            ("Cache vs RAM", "Cache is smaller and faster memory close to CPU; RAM is larger main memory."),
        ],
        "questions": [
            "What is an instruction cycle?",
            "Explain pipelining and hazards.",
            "What is cache memory and why is it needed?",
            "Differentiate combinational and sequential circuits.",
            "What is DMA?",
        ],
    },
    {
        "title": "MCAN-104: Discrete Mathematics",
        "hot": [
            "Core areas: logic, induction, sets, relations, functions, counting, algebraic structures, graphs, and trees.",
            "In viva, clarity of definitions matters more than long derivations.",
        ],
        "notes": [
            ("Logic and Proofs", [
                "Proposition is a declarative statement that is true or false. Connectives: NOT, AND, OR, implication, biconditional.",
                "p -> q is false only when p is true and q is false. Contrapositive of p -> q is not q -> not p and is logically equivalent.",
                "Predicate has variables. Quantifiers: universal for all, existential for some.",
                "Rules of inference include modus ponens, modus tollens, hypothetical syllogism, and universal instantiation.",
            ]),
            ("Induction and Number Theory", [
                "Mathematical induction proves P(n) by base case and induction step P(k) -> P(k+1).",
                "Strong induction assumes P(1)...P(k) to prove P(k+1). Useful for recurrence and divisibility problems.",
                "Euclidean algorithm finds gcd by repeated remainder: gcd(a,b)=gcd(b,a mod b).",
                "Fundamental theorem of arithmetic: every integer greater than 1 has a unique prime factorization.",
            ]),
            ("Sets, Relations, Functions", [
                "Set operations: union, intersection, difference, complement, Cartesian product, power set.",
                "Relation properties: reflexive, symmetric, antisymmetric, transitive. Equivalence relation is reflexive, symmetric, transitive.",
                "Partial order is reflexive, antisymmetric, transitive. Function maps each input to exactly one output.",
                "Injective: one-to-one. Surjective: onto. Bijective: both, so inverse exists.",
            ]),
            ("Counting and Combinatorics", [
                "Sum rule: either/or choices add. Product rule: sequential choices multiply.",
                "Permutation counts arrangements; combination counts selections. nPr = n!/(n-r)!, nCr = n!/(r!(n-r)!).",
                "Pigeonhole principle: placing n+1 objects into n boxes forces some box to contain at least 2.",
                "Inclusion-exclusion for two sets: |A union B| = |A| + |B| - |A intersection B|.",
            ]),
            ("Algebraic Structures", [
                "Semigroup: closed associative binary operation. Monoid: semigroup with identity. Group: monoid where every element has inverse.",
                "Ring has two operations, addition and multiplication. Field is a commutative ring where nonzero elements have multiplicative inverses.",
                "Boolean algebra uses variables with 0/1 and operations AND, OR, NOT; useful for digital circuits.",
            ]),
            ("Graphs and Trees", [
                "Graph G=(V,E). Degree is number of incident edges. Path has repeated vertices allowed; simple path does not repeat vertices.",
                "Connected graph has a path between every pair of vertices. Euler path uses every edge once; Hamiltonian path visits every vertex once.",
                "Tree is connected and acyclic. A tree with n vertices has n-1 edges.",
                "Graph coloring assigns colors to vertices so adjacent vertices differ. Chromatic number is minimum required colors.",
            ]),
        ],
        "comparisons": [
            ("Converse vs Contrapositive", "Converse of p -> q is q -> p. Contrapositive is not q -> not p and is equivalent to original."),
            ("Permutation vs Combination", "Permutation considers order; combination ignores order."),
            ("Equivalence vs Partial Order", "Equivalence uses symmetry; partial order uses antisymmetry."),
        ],
        "questions": [
            "State De Morgan's laws.",
            "What is mathematical induction?",
            "What is an equivalence relation?",
            "Differentiate tree and graph.",
            "What is the pigeonhole principle?",
        ],
    },
    {
        "title": "MCAN-201: Data Structure with Python",
        "hot": [
            "Learn ADT, time-space complexity, searching, stack, queue, linked list, tree, graph, sorting, and hashing.",
            "For every data structure, know operations, applications, and complexity.",
        ],
        "notes": [
            ("Basics and Complexity", [
                "Data structure organizes data for efficient operations. ADT specifies behavior, not implementation.",
                "Asymptotic notation describes growth: O upper bound, Omega lower bound, Theta tight bound.",
                "Linear search O(n), binary search O(log n) but requires sorted data.",
            ]),
            ("Stacks and Queues", [
                "Stack follows LIFO. Operations: push, pop, peek. Applications: recursion, expression evaluation, undo, parentheses matching.",
                "Queue follows FIFO. Operations: enqueue, dequeue, front. Variants: circular queue, priority queue, deque.",
                "Circular queue avoids wasted space by wrapping rear/front using modulo arithmetic.",
            ]),
            ("Linked Lists", [
                "Singly linked list node has data and next pointer. It supports dynamic memory and efficient insertion/deletion when node is known.",
                "Doubly linked list has prev and next pointers, so bidirectional traversal is possible but extra memory is needed.",
                "Circular linked list connects last node back to first, useful for round-robin scheduling.",
            ]),
            ("Trees", [
                "Tree is hierarchical. Binary tree has at most two children. BST stores left < root < right for efficient search.",
                "Traversal: inorder left-root-right, preorder root-left-right, postorder left-right-root, level order breadth-first.",
                "AVL tree is self-balancing BST. B-tree/B+ tree support disk-based indexing.",
            ]),
            ("Graphs", [
                "Graph can be directed/undirected, weighted/unweighted. Represent using adjacency matrix or adjacency list.",
                "BFS uses queue and explores level by level. DFS uses stack/recursion and explores depth first.",
                "Minimum spanning tree connects all vertices with minimum total weight. Kruskal chooses smallest safe edges; Prim grows from a start vertex.",
            ]),
            ("Sorting and Hashing", [
                "Bubble, selection, and insertion sort are usually O(n^2). Merge sort O(n log n), stable, extra space. Quick sort average O(n log n), worst O(n^2). Heap sort O(n log n).",
                "Hashing maps keys to table indices. Collisions are handled by chaining or open addressing.",
                "Open addressing methods include linear probing, quadratic probing, and double hashing.",
            ]),
        ],
        "comparisons": [
            ("Stack vs Queue", "Stack uses LIFO; queue uses FIFO."),
            ("Array vs Linked List", "Array has contiguous memory and fast indexing; linked list has dynamic nodes and easier insertion/deletion."),
            ("BFS vs DFS", "BFS uses queue and finds shortest path in unweighted graph; DFS uses stack/recursion."),
        ],
        "questions": [
            "What is ADT?",
            "Explain stack applications.",
            "What are tree traversal methods?",
            "Differentiate adjacency matrix and adjacency list.",
            "What is collision resolution in hashing?",
        ],
    },
    {
        "title": "MCAN-202: Operating System",
        "hot": [
            "Most important: process, thread, scheduling, synchronization, deadlock, memory management, file system, I/O, security.",
            "Viva often asks scheduling algorithms and deadlock conditions.",
        ],
        "notes": [
            ("OS Introduction", [
                "Operating system manages hardware and provides services to programs: process management, memory management, file system, I/O, protection, and UI.",
                "System call is the interface between user program and OS kernel. Examples: fork, exec, open, read, write.",
                "Monolithic kernel keeps services in one large kernel. Microkernel keeps only minimal services in kernel and moves others to user space.",
            ]),
            ("Processes, Threads, Scheduling", [
                "Process is a program in execution. Thread is a lightweight unit inside process sharing code/data but having its own stack and registers.",
                "Process states: new, ready, running, waiting, terminated; extended models include suspended states.",
                "Scheduling algorithms: FCFS, SJF, priority, round robin, multilevel queue, multilevel feedback queue.",
                "Preemptive scheduling can interrupt a process; non-preemptive scheduling waits until process blocks or finishes.",
            ]),
            ("Synchronization and Deadlocks", [
                "Critical section is code that accesses shared resource. Mutual exclusion avoids race conditions.",
                "Semaphore is an integer synchronization variable accessed by wait(P) and signal(V).",
                "Classical problems: producer-consumer, readers-writers, dining philosophers.",
                "Deadlock conditions: mutual exclusion, hold and wait, no preemption, circular wait. Handling: prevention, avoidance, detection, recovery.",
                "Banker's algorithm avoids unsafe resource allocation by checking if a safe sequence exists.",
            ]),
            ("Memory Management", [
                "Logical address is generated by CPU; physical address is actual RAM address. MMU translates addresses.",
                "Fragmentation: internal occurs inside allocated block; external occurs between free blocks.",
                "Paging divides logical memory into pages and physical memory into frames. Page table maps pages to frames.",
                "Virtual memory allows execution without loading entire process. Page replacement algorithms: FIFO, optimal, LRU, second chance, NRU.",
                "Thrashing occurs when system spends more time paging than executing.",
            ]),
            ("File Systems, I/O, Security", [
                "File system manages files, directories, allocation, free space, metadata, and access methods.",
                "Allocation methods: contiguous, linked, indexed. Free space can be tracked by bitmap or linked list.",
                "I/O techniques: programmed I/O, interrupt-driven I/O, DMA. Spooling queues jobs for devices like printers.",
                "Security goals include confidentiality, integrity, availability, authentication, authorization, and auditing.",
            ]),
        ],
        "comparisons": [
            ("Process vs Thread", "Process has separate address space; threads share address space within a process."),
            ("Paging vs Segmentation", "Paging uses fixed-size pages; segmentation uses logical variable-size segments."),
            ("Deadlock Prevention vs Avoidance", "Prevention breaks a deadlock condition; avoidance checks safety before allocation."),
        ],
        "questions": [
            "What are the functions of an operating system?",
            "Explain process states.",
            "What is a semaphore?",
            "State the four necessary deadlock conditions.",
            "What is virtual memory?",
        ],
    },
    {
        "title": "MCAN-203: Object Oriented Programming with Java",
        "hot": [
            "Focus on Java features, class/object, inheritance, packages, exception handling, multithreading, I/O, applets/AWT basics.",
            "Be ready to write or explain a tiny Java class, constructor, inheritance, and thread example.",
        ],
        "notes": [
            ("Java Basics", [
                "Java is object-oriented, platform independent, secure, robust, multithreaded, and distributed. Source compiles to bytecode executed by JVM.",
                "JDK contains tools for development; JRE runs Java programs; JVM executes bytecode.",
                "Java program structure usually includes class, main method, variables, statements, and methods.",
                "Garbage collector automatically frees unreachable objects.",
            ]),
            ("Classes, Objects, Arrays, Strings", [
                "Class defines data and behavior. Object is an instance. Constructor initializes object and has same name as class.",
                "Method overloading: same method name with different parameter lists. Method overriding: subclass redefines superclass method.",
                "String is immutable. StringBuffer/StringBuilder are mutable; StringBuffer is synchronized.",
                "Arrays store fixed-size homogeneous elements.",
            ]),
            ("Inheritance, Interface, Packages, Exceptions", [
                "Inheritance supports code reuse using extends. Java supports single class inheritance but multiple interface implementation.",
                "Abstract class may have abstract and concrete methods. Interface defines a contract; modern Java interfaces may also have default/static methods.",
                "Package groups related classes and helps namespace management. Access modifiers: private, default, protected, public.",
                "Exception hierarchy: Throwable -> Exception and Error. Checked exceptions are checked at compile time; unchecked exceptions are RuntimeException subclasses.",
                "try-catch-finally handles exceptions. throw throws an exception; throws declares possible exceptions.",
            ]),
            ("Multithreading and I/O", [
                "Thread can be created by extending Thread or implementing Runnable. start() creates a new thread; run() contains thread logic.",
                "Thread life cycle: new, runnable, running, blocked/waiting, terminated.",
                "Synchronization controls shared resource access using synchronized methods/blocks.",
                "Java I/O has byte streams and character streams. FileInputStream/FileOutputStream handle bytes; Reader/Writer handle characters.",
            ]),
            ("AWT, Applet, Graphics", [
                "AWT provides GUI components like Frame, Button, Label, TextField, and layout managers.",
                "Applet is an older Java program embedded in browser/applet viewer with life cycle init, start, paint, stop, destroy.",
                "Graphics class supports drawing shapes, strings, colors, and fonts.",
            ]),
        ],
        "comparisons": [
            ("JDK vs JRE vs JVM", "JDK develops, JRE runs, JVM executes bytecode."),
            ("Overloading vs Overriding", "Overloading differs by parameters in same class; overriding redefines inherited method."),
            ("Abstract Class vs Interface", "Abstract class shares base implementation; interface specifies capability/contract."),
        ],
        "questions": [
            "Why is Java platform independent?",
            "What is the difference between String and StringBuffer?",
            "Explain inheritance and interface.",
            "What is exception handling?",
            "How do you create a thread in Java?",
        ],
    },
    {
        "title": "MCAN-204: Networking",
        "hot": [
            "Prepare OSI/TCP-IP layers, addressing, routing, IPv4/IPv6, TCP/UDP, QoS, DNS/Web, and security.",
            "Be crisp with layer responsibilities and protocol examples.",
        ],
        "notes": [
            ("Introduction and Models", [
                "Data flow: simplex one-way, half-duplex both directions one at a time, full-duplex both directions simultaneously.",
                "Topologies: bus, star, ring, mesh, tree, hybrid. Networks: LAN, MAN, WAN.",
                "OSI layers: physical, data link, network, transport, session, presentation, application.",
                "TCP/IP layers: link, internet, transport, application. Protocol suite includes IP, TCP, UDP, ICMP, HTTP, DNS, SMTP.",
            ]),
            ("Addressing and Internetworking", [
                "Physical address is MAC, logical address is IP, port address identifies process, URL identifies resource.",
                "IPv4 is 32-bit dotted decimal; IPv6 is 128-bit hexadecimal and supports larger address space.",
                "ARP maps IPv4 to MAC. Routing forwards packets across networks. Unicast one-to-one, multicast one-to-many selected group, broadcast one-to-all in network.",
                "NAT maps private addresses to public address. Tunneling encapsulates one protocol inside another.",
            ]),
            ("Routing and Transport", [
                "Distance vector routing shares routing table with neighbors and uses Bellman-Ford idea. Link state routing floods link information and uses shortest path.",
                "Path vector routing, used in BGP, advertises path information between autonomous systems.",
                "TCP is connection-oriented, reliable, ordered, flow-controlled, congestion-aware. UDP is connectionless, faster, and unreliable.",
            ]),
            ("QoS, DNS, Web, Management", [
                "QoS handles delay, jitter, bandwidth, and packet loss. Techniques include traffic shaping, scheduling, resource reservation, and differentiated services.",
                "DNS maps domain names to IP addresses using hierarchical distributed name servers.",
                "HTTP is stateless application protocol for web documents. WWW uses URL, HTTP/HTTPS, HTML, browser, and web server.",
                "SNMP manages network devices using manager, agent, MIB, get/set/trap messages.",
            ]),
            ("Security", [
                "Symmetric cryptography uses same key, e.g., AES/DES. Asymmetric cryptography uses public/private keys, e.g., RSA.",
                "Diffie-Hellman securely establishes a shared key. Digital signature provides authentication, integrity, and non-repudiation.",
                "SSL/TLS secures transport, HTTPS uses HTTP over TLS. Firewall filters traffic based on rules.",
            ]),
        ],
        "comparisons": [
            ("TCP vs UDP", "TCP is reliable and connection-oriented; UDP is faster, connectionless, and does not guarantee delivery."),
            ("IPv4 vs IPv6", "IPv4 is 32-bit; IPv6 is 128-bit with huge address space and improved header design."),
            ("OSI vs TCP/IP", "OSI is a 7-layer reference model; TCP/IP is practical internet protocol suite."),
        ],
        "questions": [
            "Name all OSI layers.",
            "What is the difference between MAC address, IP address, and port number?",
            "Explain TCP three-way handshake.",
            "What is DNS?",
            "What is the difference between symmetric and asymmetric cryptography?",
        ],
    },
    {
        "title": "MCAN-301: Software Engineering using UML",
        "hot": [
            "Focus on software process, OO concepts, UML diagrams, object model, design, analysis, and testing.",
            "Viva may ask you to identify which UML diagram fits a scenario.",
        ],
        "notes": [
            ("Software Engineering", [
                "Software engineering applies systematic, disciplined, measurable approaches to software development, operation, and maintenance.",
                "Activities include requirements, analysis, design, implementation, testing, deployment, and maintenance.",
                "Good software qualities include correctness, reliability, maintainability, usability, efficiency, portability, and security.",
            ]),
            ("OO Concepts and Modelling", [
                "Object has identity, state, and behavior. Class is a template for objects.",
                "Encapsulation hides internal data. Abstraction focuses on essential features. Inheritance reuses and specializes. Polymorphism enables one interface, many implementations.",
                "Association means objects are linked. Aggregation is weak whole-part. Composition is strong ownership where part life depends on whole.",
                "Dynamic binding decides method implementation at runtime.",
            ]),
            ("UML Basics", [
                "UML is a standard visual language for modelling software systems. It is not a programming language.",
                "Structural diagrams show static structure: class, object, package, component, deployment.",
                "Behavioral diagrams show behavior: use case, sequence, collaboration/communication, activity, state chart.",
                "Common mechanisms: stereotypes, tagged values, constraints, notes.",
            ]),
            ("Important UML Diagrams", [
                "Class diagram shows classes, attributes, methods, and relationships. It is central for object model.",
                "Use case diagram shows actors and system functions. It captures functional requirements.",
                "Sequence diagram shows time-ordered messages between objects.",
                "Activity diagram models workflow. State chart models states and transitions of an object.",
                "Deployment diagram shows hardware nodes and deployed software artifacts.",
            ]),
            ("OO Analysis, Design, Testing", [
                "Unified Process phases: inception, elaboration, construction, transition.",
                "OO analysis identifies problem-domain classes, responsibilities, and relationships. OO design transforms analysis into implementable classes and components.",
                "OO testing includes unit testing of classes, integration testing of collaborating classes, scenario/use-case testing, and regression testing.",
            ]),
        ],
        "comparisons": [
            ("Aggregation vs Composition", "Aggregation is weak ownership; composition is strong ownership with dependent lifetime."),
            ("Use Case vs Sequence Diagram", "Use case shows what system does; sequence shows how objects collaborate over time."),
            ("Analysis vs Design", "Analysis says what is needed; design says how it will be built."),
        ],
        "questions": [
            "What is software engineering?",
            "Explain association, aggregation, and composition.",
            "What is UML and why is it used?",
            "Which diagram shows interaction over time?",
            "What are the phases of Unified Process?",
        ],
    },
    {
        "title": "MCAN-302: Artificial Intelligence",
        "hot": [
            "Prepare AI basics, state-space search, heuristic search, minimax/alpha-beta, knowledge representation, Prolog/Lisp idea, learning, NLP, expert systems.",
            "Viva often asks differences: BFS vs DFS, informed vs uninformed search, AI vs ML.",
        ],
        "notes": [
            ("AI and Intelligent Systems", [
                "AI studies systems that perceive, reason, learn, and act intelligently. Problems include search, planning, reasoning, language, vision, and learning.",
                "AI technique should represent knowledge, support search, handle uncertainty, and be computationally feasible.",
                "Tic-tac-toe is a classic game problem where states are board positions and actions are moves.",
            ]),
            ("Search Techniques", [
                "Problem formulation includes initial state, actions, transition model, goal test, and path cost.",
                "Uninformed search uses no domain knowledge: BFS, DFS, uniform cost, depth-limited, iterative deepening.",
                "Heuristic search uses h(n), an estimate of cost to goal. Greedy best-first uses h(n); A* uses f(n)=g(n)+h(n).",
                "Admissible heuristic never overestimates true cost. Consistent heuristic obeys triangle inequality.",
            ]),
            ("Game Playing", [
                "Minimax chooses move maximizing utility assuming opponent minimizes it.",
                "Alpha-beta pruning removes branches that cannot affect final minimax decision, improving efficiency without changing result.",
                "Iterative deepening repeatedly searches deeper depths and is useful with time limits.",
            ]),
            ("Knowledge Representation", [
                "Knowledge can be represented using rules, semantic networks, frames, scripts, logic, and ontologies.",
                "Production rule format: IF condition THEN action/conclusion. Inference can be forward chaining or backward chaining.",
                "Weak slot-and-filler structures store attribute values; strong structures include richer constraints and inheritance.",
                "Prolog is logic programming based on facts, rules, and queries. Lisp is historically important for symbolic AI.",
            ]),
            ("Learning, NLP, Expert Systems", [
                "Machine learning enables systems to improve from data. Supervised learning uses labelled data; unsupervised finds patterns; reinforcement learns through reward.",
                "Deep learning uses neural networks with many layers. CNN is important for image data.",
                "NLP enables computers to process human language: tokenization, parsing, semantics, sentiment, translation, question answering.",
                "Expert system has knowledge base, inference engine, user interface, and explanation facility.",
            ]),
        ],
        "comparisons": [
            ("BFS vs DFS", "BFS is complete and finds shallowest solution; DFS uses less memory but may get stuck in deep paths."),
            ("Forward vs Backward Chaining", "Forward starts from facts to conclusions; backward starts from goal and works backward."),
            ("AI vs ML", "AI is broader intelligent behavior; ML is a method where systems learn from data."),
        ],
        "questions": [
            "Define artificial intelligence.",
            "What is heuristic search?",
            "Explain minimax and alpha-beta pruning.",
            "What is knowledge representation?",
            "What are the components of an expert system?",
        ],
    },
    {
        "title": "MCAN-303: Design and Analysis of Algorithm",
        "hot": [
            "Prepare asymptotic notation, recurrence, divide-and-conquer, greedy, dynamic programming, graph algorithms, backtracking, branch-and-bound, lower bounds, NP-completeness.",
            "Be ready to give algorithm idea and complexity.",
        ],
        "notes": [
            ("Analysis Basics", [
                "Algorithm is a finite, unambiguous sequence of steps to solve a problem.",
                "Complexity measures resources, mainly time and space. Best, average, worst cases describe input behavior.",
                "Asymptotic notations: O upper bound, Omega lower bound, Theta tight bound.",
                "Recurrences analyze recursive algorithms. Methods include substitution, recursion tree, and Master's theorem.",
            ]),
            ("Divide and Conquer", [
                "Divide problem into subproblems, conquer recursively, combine results.",
                "Merge sort divides array, sorts halves, merges. Time O(n log n), stable, extra space O(n).",
                "Quick sort partitions around pivot. Average O(n log n), worst O(n^2), in-place on average.",
                "Strassen's matrix multiplication reduces multiplication count from 8 to 7 for submatrices.",
            ]),
            ("Greedy Method", [
                "Greedy chooses locally best option hoping for global optimum. Works when greedy-choice property and optimal substructure hold.",
                "Examples: activity selection, fractional knapsack, Huffman coding, Kruskal, Prim, Dijkstra with non-negative weights.",
                "0/1 knapsack cannot be solved optimally by simple value/weight greedy; fractional knapsack can.",
            ]),
            ("Dynamic Programming", [
                "DP solves overlapping subproblems with optimal substructure using memoization or tabulation.",
                "Matrix chain multiplication finds optimal parenthesization. 0/1 knapsack maximizes value under capacity. Assembly line scheduling minimizes production time.",
                "DP is usually heavier in memory but avoids repeated recursion.",
            ]),
            ("Graphs, Backtracking, Branch and Bound", [
                "Spanning tree connects all vertices without cycles. MST has minimum total edge weight.",
                "Prim grows one tree using minimum crossing edge. Kruskal sorts edges and adds safe edges using disjoint set.",
                "Backtracking builds partial solutions and abandons invalid branches. Examples: 8 queens, graph coloring, Hamiltonian cycle, subset sum.",
                "Branch and bound uses bounds to prune search for optimization problems. Travelling Salesperson is a classic example.",
            ]),
            ("Lower Bound and NP-Completeness", [
                "Lower bound is minimum work any algorithm must do under a model. Comparison sorting lower bound is Omega(n log n).",
                "P: solvable in polynomial time. NP: solution verifiable in polynomial time. NP-complete problems are in NP and every NP problem reduces to them.",
                "NP-hard problems are at least as hard as NP-complete but need not be in NP.",
            ]),
        ],
        "comparisons": [
            ("Greedy vs DP", "Greedy makes one local choice; DP considers subproblem combinations and stores results."),
            ("Backtracking vs Branch and Bound", "Backtracking is usually for feasibility; branch and bound is for optimization with bounds."),
            ("P vs NP", "P problems are solvable quickly; NP problems have quickly verifiable solutions."),
        ],
        "questions": [
            "What is time complexity?",
            "State Master's theorem idea.",
            "Explain merge sort and its complexity.",
            "Why does greedy not solve 0/1 knapsack optimally?",
            "What is NP-complete?",
        ],
    },
    {
        "title": "MCAN-304E: Basic Data Science",
        "hot": [
            "Prepare data science workflow, statistics, probability, hypothesis testing, regression, classification, clustering, decision tree, kNN.",
            "Know formulas for mean, variance, covariance, correlation, and hypothesis testing terms.",
        ],
        "notes": [
            ("Introduction to Data Science", [
                "Data science extracts knowledge from data using statistics, programming, domain knowledge, and communication.",
                "Workflow: define problem, collect data, clean data, explore, model, evaluate, communicate, deploy/monitor.",
                "Business use cases: customer segmentation, churn prediction, demand forecasting, fraud detection, recommendation.",
            ]),
            ("Descriptive Statistics", [
                "Population is entire group; sample is subset. Parameter describes population; statistic describes sample.",
                "Central tendency: mean, median, mode. Dispersion: range, variance, standard deviation, IQR.",
                "Covariance shows joint variation; correlation standardizes covariance between -1 and 1.",
                "Outliers can be detected using z-score or IQR rule.",
            ]),
            ("Inferential Statistics", [
                "Probability distribution describes likelihood of outcomes. Common distributions: Bernoulli, binomial, normal, Poisson.",
                "Central Limit Theorem: sample mean tends toward normal distribution as sample size grows, even if population is not normal.",
                "Confidence interval gives a range likely to contain population parameter.",
            ]),
            ("Hypothesis Testing", [
                "Null hypothesis H0 is default claim; alternative H1 is what we seek evidence for.",
                "p-value is probability of observing data as extreme as sample assuming H0 is true. If p <= alpha, reject H0.",
                "Type I error rejects true H0. Type II error fails to reject false H0.",
                "Critical value method compares test statistic with rejection region. p-value method compares p with alpha.",
            ]),
            ("Regression, Classification, Clustering", [
                "Regression predicts continuous value. Linear regression fits y = b0 + b1x + error by minimizing squared error.",
                "Classification predicts category. Logistic regression models probability using sigmoid function.",
                "kNN predicts using nearest training points. Weighted kNN gives nearer points more influence.",
                "Decision tree splits data using criteria such as information gain or Gini impurity. Pruning reduces overfitting.",
                "Clustering groups similar records without labels. k-means forms k clusters; hierarchical clustering builds nested clusters.",
            ]),
        ],
        "comparisons": [
            ("Descriptive vs Inferential", "Descriptive summarizes observed data; inferential generalizes from sample to population."),
            ("Regression vs Classification", "Regression predicts numeric values; classification predicts categories."),
            ("k-means vs Hierarchical", "k-means needs k in advance; hierarchical builds a cluster tree."),
        ],
        "questions": [
            "What is data science?",
            "What is the difference between correlation and covariance?",
            "Explain p-value.",
            "What are Type I and Type II errors?",
            "How does k-means clustering work?",
        ],
    },
    {
        "title": "MCAN-305G: Machine Learning",
        "hot": [
            "Prepare learning types, linear algebra/probability basics, regression/classification, decision trees, ensembles, neural networks, SVM, Bayesian learning, clustering, PCA/LDA.",
            "Viva often asks model assumptions, overfitting, evaluation, and supervised vs unsupervised.",
        ],
        "notes": [
            ("Introduction and Linear Algebra", [
                "Machine learning enables systems to learn patterns from data and improve performance without explicit rule programming.",
                "Supervised learning uses labelled data; unsupervised uses unlabelled data; reinforcement learning learns actions through rewards.",
                "Applications include prediction, classification, recommendation, speech, vision, medical diagnosis, and fraud detection.",
                "Scalar is single value, vector is 1D array, matrix is 2D array. Norm measures vector length.",
                "Bayes theorem: P(A|B)=P(B|A)P(A)/P(B). Expectation is weighted average; covariance measures joint variation.",
            ]),
            ("Regression and Classification", [
                "Simple linear regression uses one input; multiple linear regression uses many inputs. Least squares minimizes sum of squared errors.",
                "Gradient descent updates parameters opposite the gradient to reduce loss.",
                "Linear classification separates classes using a hyperplane. Logistic regression estimates class probability using sigmoid.",
                "Common evaluation: accuracy, precision, recall, F1-score, confusion matrix, ROC-AUC.",
            ]),
            ("Decision Trees and Ensembles", [
                "Decision tree recursively splits data. Entropy measures impurity; information gain measures reduction in entropy.",
                "Overfitting occurs when model learns noise. Control by pruning, validation, regularization, more data, simpler model.",
                "Bagging trains models on bootstrap samples and averages/votes. Random forest is bagged decision trees with feature randomness.",
                "Boosting trains models sequentially to correct previous errors. It can be powerful but sensitive to noise.",
            ]),
            ("Neural Networks", [
                "Perceptron is a linear threshold unit. It cannot solve non-linearly separable XOR alone.",
                "Multilayer neural network uses hidden layers and nonlinear activations to learn complex functions.",
                "Backpropagation computes gradients using chain rule. Learning rate controls update size.",
                "Regularization, dropout, early stopping, and more data reduce overfitting.",
            ]),
            ("SVM and Bayesian Learning", [
                "SVM finds maximum-margin separating hyperplane. Support vectors are points closest to boundary.",
                "Kernel trick maps data to higher-dimensional feature space without explicit transformation. Common kernels: linear, polynomial, RBF.",
                "Naive Bayes applies Bayes theorem with conditional independence assumption. Smoothing handles unseen probabilities.",
                "Generative models learn P(X,Y) or P(X|Y)P(Y); discriminative models learn P(Y|X) or decision boundary.",
            ]),
            ("Clustering and Dimensionality Reduction", [
                "k-means assigns points to nearest centroid and updates centroids iteratively. EM performs soft clustering using expectation and maximization steps.",
                "Hierarchical agglomerative clustering starts with individual points and repeatedly merges closest clusters.",
                "PCA reduces dimensions by finding directions of maximum variance. LDA finds directions that best separate classes.",
                "Feature selection chooses useful features; normalization scales features to comparable ranges.",
            ]),
        ],
        "comparisons": [
            ("Supervised vs Unsupervised", "Supervised learns from labelled examples; unsupervised discovers structure without labels."),
            ("Bagging vs Boosting", "Bagging trains independent models in parallel; boosting trains sequentially focusing on errors."),
            ("PCA vs LDA", "PCA is unsupervised variance maximization; LDA is supervised class separation."),
        ],
        "questions": [
            "What is machine learning?",
            "Explain gradient descent.",
            "What is overfitting?",
            "What is the kernel trick in SVM?",
            "Differentiate generative and discriminative models.",
        ],
    },
]


QA_ANSWERS = {
    "What is the difference between compiler and interpreter?": "A compiler translates the whole program into machine code before execution, so errors are reported after compilation. An interpreter translates and runs code line by line, so it is easier for interactive execution and debugging.",
    "Why are strings immutable in Python?": "Strings cannot be changed after creation. This makes them safe for hashing, dictionary keys, sharing, and memory optimization. Any string operation creates a new string.",
    "Explain try-except-finally with one example.": "try contains code that may fail, except handles the error, and finally runs cleanup code whether an error occurs or not. For example, opening a file in try, handling FileNotFoundError in except, and closing resources in finally.",
    "What is the difference between list, tuple, set, and dictionary?": "List is ordered and mutable, tuple is ordered and immutable, set stores unique unordered values, and dictionary stores key-value pairs with fast lookup by key.",
    "What is the purpose of NumPy and Pandas?": "NumPy is used for fast numerical arrays and vectorized calculations. Pandas is used for labelled tabular data, cleaning, grouping, filtering, and analysis.",
    "Explain the three-level DBMS architecture.": "The three levels are external, conceptual, and internal. External level shows user views, conceptual level shows the complete logical database, and internal level shows physical storage. It supports data independence.",
    "What is normalization and why is it needed?": "Normalization organizes tables to reduce redundancy and update anomalies. It decomposes relations using dependencies so data is stored consistently.",
    "What is a functional dependency?": "Functional dependency X -> Y means the value of attribute set X uniquely determines the value of Y. It is the main basis for normalization.",
    "Explain ACID properties.": "Atomicity means all-or-nothing transaction, Consistency preserves database rules, Isolation hides concurrent transaction effects, and Durability keeps committed data permanent.",
    "What is a trigger? How is it different from a procedure?": "A trigger is a stored program that runs automatically on events like insert, update, or delete. A procedure is called explicitly by a user or program.",
    "What is an instruction cycle?": "Instruction cycle is the sequence followed by CPU to execute an instruction: fetch, decode, execute, memory access if needed, and write back result.",
    "Explain pipelining and hazards.": "Pipelining overlaps instruction stages to improve throughput. Hazards are problems that disturb smooth flow: structural, data, and control hazards.",
    "What is cache memory and why is it needed?": "Cache is small fast memory between CPU and RAM. It stores recently or frequently used data to reduce average memory access time.",
    "Differentiate combinational and sequential circuits.": "Combinational circuit output depends only on current inputs. Sequential circuit output depends on current inputs and previous state stored in memory elements.",
    "What is DMA?": "Direct Memory Access lets an I/O device transfer data directly to or from main memory without continuous CPU involvement, improving efficiency for block transfers.",
    "State De Morgan's laws.": "The complement of A AND B is not A OR not B. The complement of A OR B is not A AND not B. These laws help simplify Boolean expressions.",
    "What is mathematical induction?": "Mathematical induction proves statements for all natural numbers using a base case and an induction step showing that if it is true for k, it is true for k+1.",
    "What is an equivalence relation?": "An equivalence relation is a relation that is reflexive, symmetric, and transitive. It partitions a set into equivalence classes.",
    "Differentiate tree and graph.": "A graph is a set of vertices and edges and may contain cycles. A tree is a connected acyclic graph and with n vertices has n-1 edges.",
    "What is the pigeonhole principle?": "If more objects are placed into fewer boxes, at least one box must contain more than one object. It is used in counting and existence proofs.",
    "What is ADT?": "An Abstract Data Type defines what operations a data structure supports, independent of how those operations are implemented.",
    "Explain stack applications.": "Stack is used in function calls, recursion, expression conversion and evaluation, parentheses matching, undo operations, and backtracking.",
    "What are tree traversal methods?": "The main traversals are inorder, preorder, postorder, and level order. Inorder visits left-root-right, preorder root-left-right, and postorder left-right-root.",
    "Differentiate adjacency matrix and adjacency list.": "Adjacency matrix uses a two-dimensional table and is good for dense graphs and fast edge lookup. Adjacency list stores neighbors and is space efficient for sparse graphs.",
    "What is collision resolution in hashing?": "Collision resolution handles two keys mapping to the same index. Common methods are separate chaining and open addressing such as linear probing, quadratic probing, and double hashing.",
    "What are the functions of an operating system?": "OS manages processes, memory, files, I/O devices, security, scheduling, resource allocation, and provides an interface between user programs and hardware.",
    "Explain process states.": "Typical process states are new, ready, running, waiting or blocked, and terminated. The scheduler moves processes between these states.",
    "What is a semaphore?": "A semaphore is a synchronization variable used to control access to shared resources. It is accessed using wait and signal operations.",
    "State the four necessary deadlock conditions.": "The four conditions are mutual exclusion, hold and wait, no preemption, and circular wait. Deadlock can occur only when all four hold together.",
    "What is virtual memory?": "Virtual memory gives a process the illusion of large continuous memory by using disk as an extension of RAM and loading pages when needed.",
    "Why is Java platform independent?": "Java source code compiles into bytecode, and bytecode runs on any system with a compatible JVM. This is called write once, run anywhere.",
    "What is the difference between String and StringBuffer?": "String is immutable, so changes create new objects. StringBuffer is mutable and synchronized, so it can modify text efficiently and safely across threads.",
    "Explain inheritance and interface.": "Inheritance lets a class reuse and extend another class using extends. An interface defines a contract of methods that a class can implement.",
    "What is exception handling?": "Exception handling manages runtime errors using try, catch, finally, throw, and throws so the program can recover or terminate gracefully.",
    "How do you create a thread in Java?": "A thread can be created by extending Thread or implementing Runnable. Calling start starts a new thread and internally invokes run.",
    "Name all OSI layers.": "From bottom to top: Physical, Data Link, Network, Transport, Session, Presentation, and Application.",
    "What is the difference between MAC address, IP address, and port number?": "MAC address identifies a network interface in the local network, IP address identifies a host across networks, and port number identifies a specific process or service.",
    "Explain TCP three-way handshake.": "TCP connection setup uses SYN from client, SYN-ACK from server, and ACK from client. After these three steps, reliable communication begins.",
    "What is DNS?": "DNS is the Domain Name System. It translates human-readable domain names into IP addresses using a distributed hierarchical naming system.",
    "What is the difference between symmetric and asymmetric cryptography?": "Symmetric cryptography uses one shared secret key for encryption and decryption. Asymmetric cryptography uses a public key and private key pair.",
    "What is software engineering?": "Software engineering is the systematic and disciplined approach to developing, testing, deploying, and maintaining reliable software within cost and time limits.",
    "Explain association, aggregation, and composition.": "Association is a general relationship between objects. Aggregation is a weak whole-part relationship. Composition is strong ownership where the part depends on the whole.",
    "What is UML and why is it used?": "UML is Unified Modeling Language. It is used to visualize, specify, document, and communicate software design through diagrams.",
    "Which diagram shows interaction over time?": "Sequence diagram shows interaction over time by arranging objects horizontally and messages vertically in chronological order.",
    "What are the phases of Unified Process?": "The phases are inception, elaboration, construction, and transition.",
    "Define artificial intelligence.": "Artificial intelligence is the field of creating systems that can perceive, reason, learn, solve problems, and act intelligently.",
    "What is heuristic search?": "Heuristic search uses problem-specific knowledge, usually an estimate of distance or cost to goal, to guide search more efficiently.",
    "Explain minimax and alpha-beta pruning.": "Minimax chooses the best move assuming the opponent also plays optimally. Alpha-beta pruning skips branches that cannot change the final minimax decision.",
    "What is knowledge representation?": "Knowledge representation is the method of storing facts, rules, relationships, and constraints so an AI system can reason with them.",
    "What are the components of an expert system?": "An expert system includes a knowledge base, inference engine, user interface, explanation facility, and often a knowledge acquisition module.",
    "What is time complexity?": "Time complexity describes how the running time of an algorithm grows with input size, usually expressed using asymptotic notation such as O, Omega, and Theta.",
    "State Master's theorem idea.": "Master's theorem gives quick asymptotic solutions for divide-and-conquer recurrences of the form T(n)=aT(n/b)+f(n) by comparing f(n) with n raised to log base b of a.",
    "Explain merge sort and its complexity.": "Merge sort divides the array into halves, recursively sorts each half, and merges them. Its time complexity is O(n log n) and it needs extra space.",
    "Why does greedy not solve 0/1 knapsack optimally?": "In 0/1 knapsack, items cannot be split, so the locally best value-to-weight choice may block a better combination. Dynamic programming is needed for guaranteed optimality.",
    "What is NP-complete?": "A problem is NP-complete if it is in NP and every problem in NP can be reduced to it in polynomial time. If any NP-complete problem is solved in polynomial time, all NP problems are.",
    "What is data science?": "Data science is the process of extracting useful knowledge and decisions from data using statistics, programming, machine learning, and domain understanding.",
    "What is the difference between correlation and covariance?": "Covariance shows whether two variables vary together but depends on scale. Correlation standardizes covariance between -1 and 1, making it easier to interpret.",
    "Explain p-value.": "p-value is the probability of getting results as extreme as the observed result assuming the null hypothesis is true. A small p-value gives evidence against the null hypothesis.",
    "What are Type I and Type II errors?": "Type I error means rejecting a true null hypothesis. Type II error means failing to reject a false null hypothesis.",
    "How does k-means clustering work?": "k-means chooses k centroids, assigns each point to the nearest centroid, updates centroids using cluster means, and repeats until assignments stabilize.",
    "What is machine learning?": "Machine learning is a branch of AI where systems learn patterns from data and use those patterns to make predictions or decisions without being explicitly programmed for every rule.",
    "Explain gradient descent.": "Gradient descent is an optimization method that repeatedly updates model parameters in the opposite direction of the loss gradient to reduce error.",
    "What is overfitting?": "Overfitting happens when a model learns noise and details of training data too well, giving high training accuracy but poor performance on new data.",
    "What is the kernel trick in SVM?": "The kernel trick lets SVM compute separation in a higher-dimensional feature space without explicitly transforming the data, enabling nonlinear classification.",
    "Differentiate generative and discriminative models.": "Generative models learn how data is generated, usually by modelling joint probability. Discriminative models learn the decision boundary or conditional probability directly.",
}


FORMULA_CHEATSHEET = [
    ("Mean", "x_bar = sum(x_i)/n"),
    ("Variance", "sigma^2 = sum((x_i - mean)^2)/n; sample variance uses n-1"),
    ("Standard deviation", "sqrt(variance)"),
    ("Covariance", "cov(X,Y) = E[(X-mu_X)(Y-mu_Y)]"),
    ("Correlation", "r = cov(X,Y)/(sigma_X sigma_Y)"),
    ("Bayes theorem", "P(A|B)=P(B|A)P(A)/P(B)"),
    ("Linear regression", "y = b0 + b1x + error"),
    ("Logistic sigmoid", "sigma(z)=1/(1+e^-z)"),
    ("Entropy", "H(S) = - sum p_i log2(p_i)"),
    ("Information gain", "IG = Entropy(parent) - weighted entropy(children)"),
    ("Precision", "TP/(TP+FP)"),
    ("Recall", "TP/(TP+FN)"),
    ("F1 score", "2PR/(P+R)"),
    ("nPr", "n!/(n-r)!"),
    ("nCr", "n!/(r!(n-r)!)"),
    ("Inclusion-exclusion", "|A union B| = |A| + |B| - |A intersection B|"),
]


LAST_MINUTE = [
    "Start every answer with a definition, then give one example, then one advantage/limitation.",
    "For algorithm questions, mention idea, data structure used, time complexity, and one application.",
    "For DBMS/OS/networking questions, draw the architecture/layers mentally before answering.",
    "For ML/Data Science, say whether the task is supervised, unsupervised, or reinforcement learning.",
    "If you forget a formula, explain the intuition and variables clearly; viva examiners often reward reasoning.",
    "Avoid one-word answers. Use 3-part structure: what it is, how it works, where used.",
]


def draw_header_footer(canvas, doc):
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(colors.HexColor("#18324a"))
    canvas.setFont("Helvetica-Bold", 8)
    canvas.drawString(1.35 * cm, height - 0.8 * cm, "MCA Grand Viva Notes")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.drawRightString(width - 1.35 * cm, height - 0.8 * cm, "Page %d" % doc.page)
    canvas.setStrokeColor(colors.HexColor("#cbd5e1"))
    canvas.line(1.35 * cm, height - 0.95 * cm, width - 1.35 * cm, height - 0.95 * cm)
    canvas.line(1.35 * cm, 1.0 * cm, width - 1.35 * cm, 1.0 * cm)
    canvas.restoreState()


def add_subject(story, subject):
    story.append(p(subject["title"], styles["Subject"]))
    story.append(p("High-yield viva focus", styles["Section"]))
    story.append(bullet_list(subject["hot"]))
    for title, items in subject["notes"]:
        story.append(p(title, styles["Section"]))
        story.append(bullet_list(items))
    data = [[p("<b>Comparison</b>", styles["Small"]), p("<b>Viva answer</b>", styles["Small"])]]
    for left, right in subject["comparisons"]:
        data.append([p(left, styles["Small"]), p(right, styles["Small"])])
    table = Table(data, colWidths=[4.1 * cm, 12.1 * cm], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 5))
    story.append(p("Likely viva questions with answers", styles["Section"]))
    qa_items = []
    for question in subject["questions"]:
        answer = QA_ANSWERS.get(question, "Answer this by giving a definition, one key point, and one example.")
        qa_items.append(f"<b>{question}</b><br/><b>Answer:</b> {answer}")
    story.append(numbered(qa_items))


def build_pdf():
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    doc = BaseDocTemplate(
        OUTPUT,
        pagesize=A4,
        rightMargin=1.35 * cm,
        leftMargin=1.35 * cm,
        topMargin=1.25 * cm,
        bottomMargin=1.35 * cm,
        title="MCA Grand Viva Notes",
        author="Codex",
    )
    frame = Frame(
        doc.leftMargin,
        doc.bottomMargin,
        doc.width,
        doc.height - 0.15 * cm,
        id="normal",
    )
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=draw_header_footer)])

    story = []
    story.append(Spacer(1, 3.4 * cm))
    story.append(p("MCA Grand Viva Notes", styles["CoverTitle"]))
    story.append(p("Subject-wise short notes based on the provided syllabus images", styles["CoverSub"]))
    story.append(Spacer(1, 0.4 * cm))
    story.append(
        p(
            "Designed for quick oral revision: definitions, key concepts, comparisons, formulas, algorithms, and common viva questions.",
            styles["CoverSub"],
        )
    )
    story.append(Spacer(1, 1.0 * cm))
    cover_table = Table(
        [
            [p("<b>Included subjects</b>", styles["Small"])],
            [p("Python Programming, RDBMS, Computer Organization, Discrete Mathematics, Data Structures, Operating Systems, Java, Networking, Software Engineering using UML, Artificial Intelligence, Design and Analysis of Algorithms, Basic Data Science, Machine Learning", styles["Small"])],
        ],
        colWidths=[16.2 * cm],
    )
    cover_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(cover_table)
    story.append(PageBreak())

    story.append(p("How to Use This PDF", styles["Subject"]))
    story.append(bullet_list(LAST_MINUTE))
    story.append(p("Formula and Definition Cheatsheet", styles["Section"]))
    cheat_data = [[p("<b>Topic</b>", styles["Small"]), p("<b>Formula / Key Point</b>", styles["Small"])]]
    for topic, formula in FORMULA_CHEATSHEET:
        cheat_data.append([p(topic, styles["Small"]), p(formula, styles["Small"])])
    cheat = Table(cheat_data, colWidths=[4.5 * cm, 11.7 * cm], hAlign="LEFT")
    cheat.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(cheat)
    story.append(PageBreak())

    for index, subject in enumerate(SUBJECTS):
        add_subject(story, subject)
        if index != len(SUBJECTS) - 1:
            story.append(Spacer(1, 10))

    doc.build(story)


if __name__ == "__main__":
    build_pdf()
