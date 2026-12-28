

## SQL editor: how to build it

The data is stored inside:
- the csv folder
- the polars datacenter of kitchen system


The sql editor should respect this rules:
- show at the left a list of the tables (divided by category: default, saved, view)
- the tables can be default and calculated
- the calculated tables can be saved or views
- if a table is saved it is saved as csv in the subfolder csv/calculated
- if a table is a view it is saved in polars, but not exported by default as csv


A default table cannot be edited by the sql editor, but the sql editor can create and delete calculated tables.

For each calculated table there is a SQL query saved in a json file. All the queries are saved inside a single json file with a list
[
     {name : table name, type: (static/view), query: """sql code"""},..
]

The query is of type select .

In the list of the calculated tables, if you select a table you should see its query.

The window of the sql editor is composed by al least these 3 panels:

- sidebar with tables list divided by sections

- header (contains the text area with the sql code, and other commands)

- viewer (contains a ctk table widget that shows the table that is selected from the datacenter) . The table viewer can be a widget like this https://github.com/Akascape/CTkTable
or like this https://customtkinter.tomschimansky.com/tutorial/tables/
You can use both and let the user choose which widget use to display the table content. 

- if a default table is selected, the logic flow should always pass by the sql text editor: the text area is filled with the query select * from SelectedTable;
Then the same function called by the button to execute the query code in polars is called to answer that text. In this way we should write less code and make it more readable

- you can call a view or a saved table in a sql query exactly like the default tables: inside polars they are treated in the same way


- there should be some default views : for example total sales grouped by day , count of sold grouped by product ... feel free to add default queries.

- a query can be saved but not executed (like the ones of the views). If a calculated saved table is already present, but its query is executed, its csv can be replaced. Or is better to just save the queries, and ask the use if he wants to save each one as a csv inside the csv/calculated folder ?
 


### other ideas and functionalities

Do you have other ideas on how we should develop this editor for kitchen system?
Feel free to add them.


## machine learning task

This will be a another task that should be done after. But it is strictly based on how the sql editor will be developed, since it will produce new tables for prediction. The framework will be for regression models developed with sklearn. How the predictions should be shown, after the model is trained ?
How the input columns should be used to define that predictions ?

However, another ui window will be dedicated to the ML framework, but the datacenter and the calculated tables will keep being at its core. So the sql editor backend should be thinked also to leave some support for the ML editor