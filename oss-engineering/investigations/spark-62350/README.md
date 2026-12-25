# SPARK-62350 reproduction scripts
Prototypes here are throwaway experiments, not a proposed patch. Wall times came from a shared VM (load 10-16): indicative only.

Stock release (pyspark 4.3.0):
    uv venv -p 3.13 VENV && uv pip install -p VENV/bin/python pyspark
    VENV/bin/python repro_optimizer_scaling.py 2,8,12,14,16,17,18,19,20 3
    VENV/bin/python repro_withcolumn.py

Real master without building Spark (ASF snapshot jars; jar revision 63be6f82dd27, 2026-12-24):
    mkdir W && cp snapshot-pom.xml W/pom.xml && (cd W && mvn -q dependency:copy-dependencies -DoutputDirectory=$PWD/jars)
    export SCALA_JARS=VENV/lib/python3.13/site-packages/pyspark/jars      # supplies the Scala 2.13 compiler
    P=org.apache.spark.sql.catalyst.optimizer
    ./run_scala.sh W/jars W/out "GrowthTrace.scala SanityCheck.scala OtherSites.scala FailingDefs.scala" $P.GrowthTrace trace time
    ./run_scala.sh W/jars W/out "" $P.OtherSites      # also $P.SanityCheck, $P.FailingDefs

Prototypes, compiled as an overlay placed before the jars:
    python3 make_prototypes.py CATALYST_SRC W/pA W/pB   # CATALYST_SRC=.../sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst
    java -Xmx2500m -Xss16m -cp "$SCALA_JARS/*" scala.tools.nsc.Main -nowarn -d W/outB -cp "$(ls W/jars/*.jar | tr '\n' ':')" W/pB/*.scala   # mkdir W/outB first; same for A
    EXTRA_CP=W/out ./run_scala.sh W/jars W/outB "" $P.GrowthTrace trace time
    # Variant C (the recommendation) = B minus the FoldablePropagation change: copy outB to outC, delete outC/**/FoldablePropagation*

Upstream suites against a variant: resolve snapshot-tests-pom.xml into W/tjars, then run org.scalatest.tools.Runner with the
overlay first on the classpath, -Dspark.testing=true, and -R on the spark-catalyst tests jar. Suites run are listed in results/suites-*.txt.
